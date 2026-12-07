"""Anchor-catalog harvester and grounding-gap report (D31, docs/04 §4.1 and §4.6, docs/10 M5-4b).

Reads the index page of each `harvest: auto` catalog in kb/vocab/concept-sources.yaml and keeps
item names + URLs only, never their text. The report shows, per catalog:
- coverage: how many items match a KB concept (by grounding, id or alias);
- gaps: items with no concept (candidates for new concepts, maintainer review);
- stale groundings: concepts grounded on an item the catalog no longer lists (renamed or removed).
"""

from __future__ import annotations

import re
import sqlite3
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from kbcore.loader import load_kb
from kbcore.models import Concept
from kbcore.query import normalise_term
from kbcore.vocab import ConceptSource, load_vocab
from kbingest.fetch.client import Fetcher, FetchError
from kbingest.fetch.sanitize import Link, Sanitized, sanitize_html, sanitize_markdown
from kbingest.harvest.base import github_repo
from kbingest.state import utcnow

_NOISE = re.compile(
    r"^(?:click|here|pdf|download|edit|sign in|log ?in|next|previous|back|home|more|"
    r"read more|contents|table of contents|index|top)\b|translation",
    re.I,
)


# raw.githubusercontent.com is case-sensitive, and some repos use readme.md.
README_NAMES = ("README.md", "readme.md", "Readme.md")


def index_urls(source: ConceptSource) -> tuple[list[str], bool]:
    """(URLs to try in order, is_markdown). GitHub repos are read through their raw README."""
    repo = github_repo(source.url)
    if repo:
        owner_repo = repo.removeprefix("https://github.com/")
        base = f"https://raw.githubusercontent.com/{owner_repo}/HEAD/"
        return [base + name for name in README_NAMES], True
    return [source.url], False


def fetch_index(fetcher: Fetcher, source: ConceptSource) -> tuple[str, bool]:
    """(text, is_markdown) of the catalog's index; a 404 moves on to the next README spelling."""
    urls, markdown = index_urls(source)
    for i, url in enumerate(urls):
        try:
            return fetcher.get(url, api=markdown).text, markdown  # raw READMEs are data files
        except FetchError as exc:
            if exc.status != 404 or i == len(urls) - 1:
                raise
    raise AssertionError("unreachable")  # pragma: no cover


def in_scope(source: ConceptSource, url: str) -> bool:
    """Whether a URL is one the harvester can list for this catalog: an in-page anchor of a
    GitHub README catalog, or a page on the same site below the index page's directory."""
    u = urlsplit(url)
    if github_repo(source.url):
        return bool(u.fragment) and github_repo(url) == github_repo(source.url)
    base = urlsplit(source.url)
    base_dir = base.path if base.path.endswith("/") else base.path.rsplit("/", 1)[0] + "/"
    return (
        (u.hostname or "").removeprefix("www.") == (base.hostname or "").removeprefix("www.")
        and u.path.startswith(base_dir)
        and u.path.rstrip("/") != base.path.rstrip("/")
        and not u.fragment
    )


def _url_key(url: str) -> str:
    u = urlsplit(url)
    host = (u.hostname or "").removeprefix("www.")
    return f"{host}{u.path.rstrip('/')}#{u.fragment}".lower()


def item_links(source: ConceptSource, page: Sanitized) -> list[Link]:
    """Links that look like catalog items (see `in_scope`). Navigation and duplicates dropped."""
    seen: set[tuple[str, str]] = set()
    out: list[Link] = []
    for link in page.links:
        text = link.text.strip()
        if not 3 <= len(text) <= 80 or _NOISE.search(text):
            continue
        key = (text.lower(), link.url)
        if in_scope(source, link.url) and key not in seen:
            seen.add(key)
            out.append(Link(text, link.url))
    return out


def harvest_catalogs(
    fetcher: Fetcher, con: sqlite3.Connection, kb_root: Path, only: Iterable[str] = ()
) -> dict[str, int]:
    """Harvest every `harvest: auto` catalog (or only the given ids); returns items per catalog."""
    wanted = set(only)
    counts: dict[str, int] = {}
    for source in load_vocab(kb_root).concept_sources.values():
        if source.harvest != "auto" or (wanted and source.id not in wanted):
            continue
        run_id = con.execute(
            "INSERT INTO harvest_runs (source, started_at, status) VALUES (?, ?, 'running')",
            (f"catalog:{source.id}", utcnow()),
        ).lastrowid
        try:
            text, markdown = fetch_index(fetcher, source)
            page = (sanitize_markdown if markdown else sanitize_html)(text, source.url)
            items = item_links(source, page)
        except Exception as exc:
            con.execute(
                "UPDATE harvest_runs SET status='failed', finished_at=?, error=? WHERE id=?",
                (utcnow(), f"{type(exc).__name__}: {exc}"[:500], run_id),
            )
            counts[source.id] = -1
            continue
        now = utcnow()
        con.execute("BEGIN")
        for link in items:
            con.execute(
                "INSERT INTO catalog_items (catalog, item, url, first_seen, last_seen) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(catalog, url, item) "
                "DO UPDATE SET last_seen = excluded.last_seen",
                (source.id, link.text, link.url, now, now),
            )
        con.execute(
            "UPDATE harvest_runs SET status='ok', finished_at=?, mentions=? WHERE id=?",
            (now, len(items), run_id),
        )
        con.execute("COMMIT")
        counts[source.id] = len(items)
    return counts


@dataclass(frozen=True)
class CatalogCoverage:
    catalog: str
    items: int
    matched: int
    unmatched: list[str]  # item names with no concept
    stale: list[tuple[str, str]]  # (concept id, grounding item the catalog no longer lists)
    unchecked: int  # groundings outside the harvested index (e.g. book chapters): not checkable

    @property
    def coverage(self) -> float:
        return self.matched / self.items if self.items else 0.0


def current_items(con: sqlite3.Connection) -> dict[str, list[tuple[str, str]]]:
    """(item, url) pairs from each catalog's latest successful harvest."""
    out: dict[str, list[tuple[str, str]]] = defaultdict(list)
    rows = con.execute(
        "SELECT c.catalog, c.item, c.url FROM catalog_items c "
        "JOIN (SELECT catalog, max(last_seen) AS seen FROM catalog_items GROUP BY catalog) l "
        "ON l.catalog = c.catalog AND l.seen = c.last_seen ORDER BY c.catalog, c.item, c.url"
    ).fetchall()
    for catalog, item, url in rows:
        out[catalog].append((item, url))
    return dict(out)


def grounding_report(con: sqlite3.Connection, kb_root: Path) -> list[CatalogCoverage]:
    """Items match a concept by name (id, alias or grounding item) or by grounding URL; catalogs
    shorten names ("Publish-Subscr. Channel"), so the URL is often the reliable link."""
    sources = load_vocab(kb_root).concept_sources
    concepts = [d.entry for d in load_kb(kb_root).documents if isinstance(d.entry, Concept)]
    names: set[str] = set()  # every concept id and alias, normalised
    grounded_names: dict[str, set[str]] = defaultdict(set)
    grounded_urls: dict[str, set[str]] = defaultdict(set)
    groundings: dict[str, list[tuple[str, str, str]]] = defaultdict(list)  # cid, item, url
    for c in concepts:
        names |= {normalise_term(t) for t in (c.id, *c.aliases)}
        for g in c.grounding:
            if g.source and g.item:
                grounded_names[g.source].add(normalise_term(g.item))
                grounded_urls[g.source].add(_url_key(g.url))
                groundings[g.source].append((c.id, g.item, g.url))
    report = []
    for catalog, pairs in sorted(current_items(con).items()):
        by_name: dict[str, list[str]] = defaultdict(list)  # item name -> url keys
        for item, url in pairs:
            by_name[item].append(_url_key(url))
        hit = {
            item
            for item, urls in by_name.items()
            if normalise_term(item) in grounded_names[catalog] | names
            or any(u in grounded_urls[catalog] for u in urls)
        }
        listed_names = {normalise_term(i) for i in by_name}
        listed_urls = {u for urls in by_name.values() for u in urls}
        stale, unchecked = [], 0
        source = sources.get(catalog)
        for cid, item, url in groundings[catalog]:
            if source is None or not in_scope(source, url):
                unchecked += 1
            elif normalise_term(item) not in listed_names and _url_key(url) not in listed_urls:
                stale.append((cid, item))
        report.append(
            CatalogCoverage(
                catalog,
                len(by_name),
                len(hit),
                sorted(set(by_name) - hit),
                sorted(stale),
                unchecked,
            )
        )
    return report
