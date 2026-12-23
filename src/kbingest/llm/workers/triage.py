"""Triage worker: top candidates -> one Batch API job -> stub drafts (docs/04 §4.4, docs/10 M6-3).

1. `select_candidates`: highest importance, not in the KB, not triaged with this prompt version,
   not in a batch that is still running.
2. `build_items`: candidate facts plus the sanitized start of the README. Injection phrases found
   by the sanitizer travel with the item and quarantine its draft (docs/08 L1).
3. `submit_batch` / `collect_batch` (llm/batch.py): price guard, ledger, validation, recording.
4. `make_draft`: the LLM provides only category, abstract, tags and the "What it is" text. Links,
   licence and maintenance come from the harvested data (docs/08 L3: key facts from structured
   sources). Each draft is checked (taxonomy, tags, serve-safe rules, id collisions, confidence)
   and then validated with `kb validate` on a temporary copy of the KB.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import sqlite3
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import yaml

from kbcore.loader import load_kb
from kbcore.models import Concept, Kind
from kbcore.query import normalise_term
from kbcore.validate import validate_kb
from kbcore.validate.serve_safe import HIDDEN, HTML, INSTRUCTIONS, MARKETING, URL
from kbcore.vocab import Vocab, load_vocab
from kbingest.checks import licence_files
from kbingest.checks.grounding import (
    Denylist,
    denylisted_links,
    licence_disagreement,
    load_denylist,
    unsupported_claims,
)
from kbingest.checks.identity import (
    Reference,
    evidence,
    lookalikes,
    repo_path,
    slug_only_name,
)
from kbingest.checks.licences import OSI_APPROVED, family, licence_facet, normalise
from kbingest.fetch.client import Fetcher, FetchError
from kbingest.fetch.sanitize import flag_injection, sanitize_markdown
from kbingest.harvest.base import (
    MARKDOWN_READMES,
    README_NAMES,
    fetch_readme,
    github_repo,
    readme_urls,
    web_key,
)
from kbingest.llm.batch import BatchItem, BatchOutcome, revalidate_batch
from kbingest.llm.schemas import TriageOutput
from kbingest.state import utcnow

TASK = "triage"
README_CHARS = 4000
MIN_SOURCE_CHARS = 200  # less than this is no source text: the model would write from memory
MIN_CONFIDENCE = 0.5  # below this a draft is quarantined (to be tuned from real outputs, D24)
ACTIVE_DAYS, INACTIVE_DAYS = 183, 548  # maintenance facet rules (kb/vocab/facets/_shared.yaml)


@dataclass(frozen=True)
class Candidate:
    key: str
    name: str
    repo_url: str | None
    homepage: str | None
    wikidata_qid: str | None
    importance: float
    sources: list[str]
    categories: list[str]


@dataclass(frozen=True)
class Facts:
    """Deterministic facts about a candidate from its harvested mentions."""

    licenses: list[str] = field(default_factory=list)
    stars: int | None = None
    last_activity: dt.datetime | None = None
    archived: bool = False
    license_by_source: dict[str, set[str]] = field(default_factory=dict)
    created: dt.datetime | None = None
    licence_verified: bool = False  # read from the project's own licence files
    licence_problems: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Draft:
    subject: str
    entry_id: str
    category: str
    text: str
    status: str  # draft | quarantined | rejected
    reasons: list[str]
    llm_output_id: int | None = None

    @property
    def rel_path(self) -> str:
        return f"components/{self.category}/{self.entry_id}.md"


# ---------------------------------------------------------------------------------- selection


def select_candidates(con: sqlite3.Connection, limit: int, prompt_version: str) -> list[Candidate]:
    rows = con.execute(
        "SELECT key, name, repo_url, homepage, wikidata_qid, importance, sources, categories "
        "FROM candidates c WHERE in_kb IS NULL "
        "AND (repo_url IS NOT NULL OR homepage IS NOT NULL) "
        # Skip a valid answer from any prompt version (a prompt bump must not re-send good
        # work) and a failed answer from this version; retry only failures of older versions.
        "AND NOT EXISTS (SELECT 1 FROM llm_outputs o WHERE o.task = ? AND o.subject = c.key "
        "                AND (o.valid = 1 OR o.prompt_version = ?)) "
        "AND NOT EXISTS (SELECT 1 FROM llm_batch_items i JOIN llm_batches b ON b.id = i.batch_id "
        "                WHERE i.subject = c.key AND b.task = ? "
        "                AND b.state IN ('submitting', 'submitted')) "
        "ORDER BY importance DESC, key LIMIT ?",
        (TASK, prompt_version, TASK, limit),
    ).fetchall()
    return [_candidate(r) for r in rows]


def load_candidate(con: sqlite3.Connection, key: str) -> Candidate | None:
    row = con.execute(
        "SELECT key, name, repo_url, homepage, wikidata_qid, importance, sources, categories "
        "FROM candidates WHERE key = ?",
        (key,),
    ).fetchone()
    return _candidate(row) if row else None


def _candidate(r: tuple[Any, ...]) -> Candidate:
    return Candidate(r[0], r[1], r[2], r[3], r[4], float(r[5]), json.loads(r[6]), json.loads(r[7]))


def _date(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    try:
        d = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.UTC)


def _homepage_mentions(con: sqlite3.Connection, c: Candidate) -> list[int]:
    """Mentions that name no repo but have this candidate's homepage, under the same rule as
    dedupe.py: none if another repo uses that homepage too. A homepage is only a claim, so it must
    never lend a repo the stars, age or licence of another project."""
    home = web_key(c.homepage)
    if home is None:
        return []
    host = home.removeprefix("web:").split("/")[0]
    same = [
        (rowid, repo)
        for rowid, repo, url in con.execute(
            "SELECT rowid, repo_url, homepage FROM mentions WHERE homepage LIKE ?", (f"%{host}%",)
        )
        if web_key(url) == home
    ]
    if c.repo_url and any(repo and repo != c.repo_url for _, repo in same):
        return []
    return [rowid for rowid, repo in same if not repo]


def facts_for(con: sqlite3.Connection, c: Candidate) -> Facts:
    by_homepage = _homepage_mentions(con, c)
    rows = con.execute(
        "SELECT license, stars, pushed_at, last_release, archived, source, created_at "
        "FROM mentions "
        "WHERE (repo_url IS NOT NULL AND repo_url = ?) OR (wikidata_qid IS NOT NULL AND "
        f"wikidata_qid = ?) OR rowid IN ({', '.join('?' * len(by_homepage))})",
        (c.repo_url, c.wikidata_qid, *by_homepage),
    ).fetchall()
    licenses = sorted(normalise(str(r[0]) for r in rows if r[0]))
    stars = [int(r[1]) for r in rows if r[1] is not None]
    dates = [d for r in rows for d in (_date(r[2]), _date(r[3])) if d]
    by_source: dict[str, set[str]] = {}
    for r in rows:
        if r[0]:
            by_source.setdefault(str(r[5]), set()).update(x for x in str(r[0]).split(";") if x)
    created = [d for r in rows if (d := _date(r[6]))]
    return Facts(
        licenses=licenses,
        stars=max(stars) if stars else None,
        last_activity=max(dates) if dates else None,
        archived=any(r[4] for r in rows),
        license_by_source=by_source,
        created=min(created) if created else None,
    )


def verify_licence(con: sqlite3.Connection, c: Candidate, f: Facts) -> Facts:
    """Replace registry licence data with what the project's own files say, when that is clear;
    otherwise record why a person has to look."""
    stored = licence_files.load(con, repo_path(c.repo_url))
    if stored is None:
        return replace(f, licence_problems=["licence files not checked: run `kb ingest licences`"])
    result = licence_files.assess(stored, cached_readme(con, c.repo_url) or "")
    if not result.verified:
        return replace(f, licence_problems=result.problems)
    return replace(
        f,
        licenses=result.licences,
        license_by_source={"repository": set(result.licences)},
        licence_verified=True,
    )


# ------------------------------------------------------------------------------- prompt input


@dataclass(frozen=True)
class PromptContext:
    scope: str
    categories: str
    concepts: str


def prompt_context(kb_root: Path, vocab: Vocab) -> PromptContext:
    """scope.md (verbatim, docs/04 §4.4), component categories and concept ids."""
    scope_file = kb_root.parent / "scope.md"
    scope = scope_file.read_text(encoding="utf-8") if scope_file.is_file() else ""
    cats = vocab.categories[Kind.COMPONENT]
    concepts = sorted(
        d.entry.id for d in load_kb(kb_root).documents if isinstance(d.entry, Concept)
    )
    return PromptContext(
        scope=scope.strip(),
        categories="\n".join(f"{p}: {c.title}" for p, c in sorted(cats.items())),
        concepts=", ".join(concepts),
    )


def readme_excerpt(fetcher: Fetcher, c: Candidate) -> tuple[str, tuple[str, ...]]:
    """(sanitized start of the README or "", injection phrases in that excerpt). Only the excerpt is
    sent to the LLM, so only the excerpt is checked: text the model never reads can't steer it
    (8 of 12 flags in the first 200 READMEs were beyond the excerpt)."""
    if not github_repo(c.repo_url):
        return "", ()
    try:
        text = fetch_readme(fetcher, c.repo_url)
    except FetchError:
        return "", ()
    if text is None:
        return "", ()
    excerpt = excerpt_of(text, c.repo_url)
    return excerpt, flag_injection(excerpt)


def excerpt_of(readme: str, repo_url: str | None) -> str:
    """Exactly what the LLM is given of a README: sanitized, then cut to README_CHARS."""
    return sanitize_markdown(readme, github_repo(repo_url)).text[:README_CHARS]


def cached_excerpt(
    con: sqlite3.Connection, repo_url: str | None, names: Iterable[str] = README_NAMES
) -> str | None:
    """The README excerpt rebuilt offline from the fetch cache (None if never fetched)."""
    text = cached_readme(con, repo_url, names)
    return None if text is None else excerpt_of(text, repo_url)


def cached_readme(
    con: sqlite3.Connection, repo_url: str | None, names: Iterable[str] = README_NAMES
) -> str | None:
    for url in readme_urls(repo_url, names):
        row = con.execute(
            "SELECT body FROM fetch_cache WHERE url = ? AND status = 200", (url,)
        ).fetchone()
        if row:
            return bytes(row[0]).decode("utf-8", errors="replace")
    return None


def candidate_data(c: Candidate, f: Facts) -> dict[str, Any]:
    """The candidate facts given to the LLM (and used as grounding source text)."""
    return {
        "name": c.name,
        "repository": c.repo_url,
        "homepage": c.homepage,
        "licenses": f.licenses,
        "stars": f.stars,
        "listed_by": c.sources,
        "source_categories": c.categories[:8],
    }


def build_items(
    fetcher: Fetcher, con: sqlite3.Connection, ctx: PromptContext, candidates: Iterable[Candidate]
) -> list[BatchItem]:
    items = []
    for c in candidates:
        f = facts_for(con, c)
        readme, suspicious = readme_excerpt(fetcher, c)
        data = candidate_data(c, f)
        values = {
            "scope": ctx.scope,
            "categories": ctx.categories,
            "concepts": ctx.concepts,
            "candidate": json.dumps(data, ensure_ascii=False, indent=1),
            "readme": readme or "(no README available)",
        }
        items.append(BatchItem(c.key, values, suspicious, source_text=readme))
    return items


# --------------------------------------------------------------------------------------- drafts


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return re.sub(r"-{2,}", "-", slug)


def known_names(kb_root: Path) -> tuple[set[str], dict[str, str]]:
    """(normalised ids and aliases of every entry, concept term -> concept id). A draft id must
    not collide with the first; tags may only name concepts (D6)."""
    names: set[str] = set()
    concepts: dict[str, str] = {}
    for d in load_kb(kb_root).documents:
        terms = {normalise_term(t) for t in (d.entry.id, *d.entry.aliases)}
        names |= terms
        if isinstance(d.entry, Concept):
            concepts.update(dict.fromkeys(terms, d.entry.id))
    return names, concepts


def _lint(field_name: str, text: str) -> list[str]:
    """The serve-safe rules (docs/08 L5) applied to one generated field."""
    found = []
    for label, pattern in (("URL", URL), ("HTML", HTML), ("hidden characters", HIDDEN),
                           ("marketing language", MARKETING)):  # fmt: skip
        if pattern.search(text):
            found.append(f"{field_name}: {label}")
    if any(p.search(text) for p in INSTRUCTIONS):
        found.append(f"{field_name}: text addressed to AI agents")
    return found


def maintenance(f: Facts, now: dt.datetime) -> str | None:
    if f.archived:
        return "archived"
    if f.last_activity is None:
        return None
    days = (now - f.last_activity).days
    if days <= ACTIVE_DAYS:
        return "active"
    if days >= INACTIVE_DAYS:
        return "inactive"
    return None


def make_draft(
    c: Candidate,
    f: Facts,
    out: TriageOutput,
    *,
    suspicious: tuple[str, ...],
    vocab: Vocab,
    known: set[str],
    concepts: dict[str, str],
    now: dt.datetime,
    llm_output_id: int | None = None,
) -> Draft | None:
    """A stub draft for an in-scope answer (None when out of scope)."""
    if not out.in_scope or not out.category or not out.abstract or not out.what_it_is:
        return None
    entry_id = slugify(c.name) or slugify(c.key.split("/")[-1])
    reasons: list[str] = []
    status = "draft"

    def flag(level: str, reason: str) -> None:
        nonlocal status
        reasons.append(reason)
        if level == "rejected" or status == "draft":
            status = level

    if not vocab.has_category(Kind.COMPONENT, out.category):
        flag("rejected", f"unknown category {out.category!r}")
    if normalise_term(entry_id) in known or normalise_term(c.name) in known:
        flag("rejected", f"id {entry_id!r} collides with an existing entry or alias")
    for problem in _lint("abstract", out.abstract) + _lint("what_it_is", out.what_it_is):
        flag("quarantined", problem)
    if suspicious:
        flag("quarantined", f"source text flagged: {', '.join(suspicious)}")
    if out.confidence < MIN_CONFIDENCE:
        flag("quarantined", f"low confidence {out.confidence:.2f}")
    if out.proposed_new_category:
        reasons.append(f"proposes a new category: {out.proposed_new_category}")
    if c.homepage and not c.homepage.startswith("https://"):
        reasons.append(f"homepage {c.homepage} is not https; the repo is used instead")

    tags = list(dict.fromkeys(concepts[normalise_term(t)] for t in out.tags
                              if normalise_term(t) in concepts))  # fmt: skip
    dropped = [t for t in out.tags if normalise_term(t) not in concepts]
    if dropped:
        reasons.append(f"dropped unknown tags: {', '.join(dropped)}")

    facets: dict[str, Any] = {}
    allowed = vocab.facets_for(out.category) if status != "rejected" else {}
    if "license" in allowed:
        licence = licence_facet(f.licenses, allowed["license"].values)
        if licence.values:
            facets["license"] = licence.values
        if f.licence_verified and "license_class" in allowed:
            osi = all(family(x) in OSI_APPROVED for x in f.licenses)
            facets["license_class"] = ["open_source" if osi else "source_available"]
        if licence.unknown:
            flag("quarantined", f"L3: licence not in the vocabulary: {', '.join(licence.unknown)}")
        if licence.ambiguous:
            reasons.append(
                f"licence facet left out: {', '.join(licence.ambiguous)} has no exact match in "
                "the vocabulary (only / or-later)"
            )
    state = maintenance(f, now)
    if state and "maintenance" in allowed and state in allowed["maintenance"].values:
        facets["maintenance"] = state

    links = draft_links(c)
    front: dict[str, Any] = {
        "id": entry_id,
        "kind": "component",
        "level": "stub",
        "reviewed": False,
        "category": out.category,
        "abstract": out.abstract,
    }
    if tags:
        front["tags"] = tags
    if facets:
        front["facets"] = facets
    if links:
        front["links"] = links
    text = (
        "---\n"
        + yaml.safe_dump(front, sort_keys=False, allow_unicode=True, width=100)
        + "---\n\n## What it is\n\n"
        + out.what_it_is.strip()
        + "\n"
    )
    return Draft(c.key, entry_id, out.category, text, status, reasons, llm_output_id)


def draft_links(c: Candidate) -> dict[str, str]:
    """Homepage and repo, https only (entries require it; plain http can be hijacked). Every
    component needs a homepage (pinned identity), so a GitHub repo stands in for a missing or
    non-https one."""
    repo = github_repo(c.repo_url)
    home = c.homepage if c.homepage and c.homepage.startswith("https://") else repo
    return {k: v for k, v in (("homepage", home), ("repo", repo)) if v}


# ------------------------------------------------------------------ L3 / L4 checks (M6-4)

TOP_REFERENCES = 500  # candidates a newcomer must not imitate: the most important ones


@dataclass(frozen=True)
class References:
    kb: list[Reference]
    candidates: list[tuple[float, str, Reference]]  # importance, candidate key, reference

    def for_candidate(self, c: Candidate) -> list[Reference]:
        """KB entries plus candidates more important than `c` (never `c` itself)."""
        above = [r for imp, key, r in self.candidates if imp > c.importance and key != c.key]
        return self.kb + above


def identity_references(con: sqlite3.Connection, kb_root: Path) -> References:
    from kbcore.models import Component

    kb = []
    for d in load_kb(kb_root).documents:
        e = d.entry
        if isinstance(e, Component):
            repo = e.links.get("repo")
            kb.append(
                Reference(
                    f"KB entry {e.id}",
                    tuple(normalise_term(t) for t in (e.id, *e.aliases)),
                    repo_path(repo),
                    cached_excerpt(con, repo),
                )
            )
    rows = con.execute(
        "SELECT key, name, repo_url, importance FROM candidates ORDER BY importance DESC LIMIT ?",
        (TOP_REFERENCES,),
    ).fetchall()
    cands = [
        (
            float(imp),
            key,
            Reference(
                f"candidate {name} ({key})",
                (normalise_term(name),),
                repo_path(repo),
                cached_excerpt(con, repo),
            ),
        )
        for key, name, repo, imp in rows
    ]
    return References(kb, cands)


def apply_checks(
    draft: Draft,
    c: Candidate,
    f: Facts,
    out: TriageOutput,
    *,
    readme: str | None,
    references: References,
    denylist: Denylist,
    now: dt.datetime,
) -> Draft:
    """L3 grounding and L4 identity checks; any finding quarantines the draft."""
    if draft.status == "rejected":
        return draft
    repo = repo_path(c.repo_url)
    if same := next((r.label for r in references.kb if repo and r.repo == repo), None):
        return replace(draft, status="rejected", reasons=[*draft.reasons, f"already in: {same}"])
    sources = [readme or "", json.dumps(candidate_data(c, f), ensure_ascii=False)]
    generated = "\n".join([out.abstract or "", out.what_it_is or ""])
    found = [f"L3: {r}" for r in unsupported_claims(generated, sources, f.licenses)]
    if len((readme or "").strip()) < MIN_SOURCE_CHARS:
        found.append("L3: the model had no README, so the text is ungrounded")
    found += [f"L3: {p}" for p in f.licence_problems]
    if (disagreement := licence_disagreement(f.license_by_source)) is not None:
        found.append(f"L3: {disagreement}")
    found += [f"L3: {r}" for r in denylisted_links(draft_links(c), denylist)]
    found += [
        f"L4: {r}" for r in lookalikes(c.name, c.repo_url, readme, references.for_candidate(c))
    ]
    if name_problem := slug_only_name(
        c.name, c.sources, [out.abstract or "", out.what_it_is or ""]
    ):
        found.append(f"L4: {name_problem}")
    found += [f"L4: {r}" for r in evidence(c.sources, f.created, now, f.stars)]
    if not found:
        return draft
    return replace(draft, status="quarantined", reasons=draft.reasons + found)


def validate_drafts(drafts: list[Draft], kb_root: Path) -> list[Draft]:
    """Run the full `kb validate` on a temporary copy of the KB with the non-rejected drafts
    added; drafts with errors become `rejected`."""
    candidates = [d for d in drafts if d.status != "rejected"]
    if not candidates:
        return drafts
    errors: dict[str, list[str]] = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "kb"
        shutil.copytree(kb_root, root, ignore=shutil.ignore_patterns("_index.md"))
        for d in candidates:
            target = root / d.rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(d.text, encoding="utf-8", newline="\n")
        for issue in validate_kb(root).errors:
            errors.setdefault(issue.path, []).append(f"kb validate: {issue.rule}: {issue.message}")
    return [
        replace(d, status="rejected", reasons=d.reasons + errors[d.rel_path])
        if d.rel_path in errors and d.status != "rejected"
        else d
        for d in drafts
    ]


def store_drafts(con: sqlite3.Connection, drafts: Iterable[Draft]) -> None:
    con.executemany(
        "INSERT INTO drafts (subject, entry_id, category, rel_path, text, status, reasons, "
        "llm_output_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(subject) DO UPDATE SET entry_id=excluded.entry_id, "
        "category=excluded.category, rel_path=excluded.rel_path, text=excluded.text, "
        "status=excluded.status, reasons=excluded.reasons, "
        "llm_output_id=excluded.llm_output_id, created_at=excluded.created_at",
        [
            (
                d.subject,
                d.entry_id,
                d.category,
                d.rel_path,
                d.text,
                d.status,
                json.dumps(d.reasons, ensure_ascii=False),
                d.llm_output_id,
                utcnow(),
            )
            for d in drafts
        ],
    )


def _superseded(con: sqlite3.Connection, o: BatchOutcome[TriageOutput]) -> bool:
    """A newer valid answer exists: reprocessing an old batch must not bring the old one back."""
    row = con.execute(
        "SELECT 1 FROM llm_outputs WHERE task = ? AND subject = ? AND valid = 1 AND id > ?",
        (TASK, o.subject, o.output_id),
    ).fetchone()
    return row is not None


def drafts_from_outcomes(
    con: sqlite3.Connection,
    outcomes: list[BatchOutcome[TriageOutput]],
    kb_root: Path,
    now: dt.datetime | None = None,
) -> list[Draft]:
    """Turn one collected triage batch into validated, stored drafts."""
    now = now or dt.datetime.now(dt.UTC)
    vocab = load_vocab(kb_root)
    known, concepts = known_names(kb_root)
    references = identity_references(con, kb_root)
    denylist = load_denylist()
    drafts = []
    for o in outcomes:
        c = load_candidate(con, o.subject)
        if o.output is None or c is None or _superseded(con, o):
            continue
        facts = verify_licence(con, c, facts_for(con, c))
        # Batch 1 predates stored source texts; it only looked for Markdown READMEs.
        source = o.source_text
        if source is None:
            source = cached_excerpt(con, c.repo_url, MARKDOWN_READMES)
        draft = make_draft(
            c,
            facts,
            o.output,
            suspicious=o.suspicious,
            vocab=vocab,
            known=known,
            concepts=concepts,
            now=now,
            llm_output_id=o.output_id,
        )
        if draft:
            drafts.append(
                apply_checks(
                    draft,
                    c,
                    facts,
                    o.output,
                    readme=source,
                    references=references,
                    denylist=denylist,
                    now=now,
                )
            )
    drafts = validate_drafts(drafts, kb_root)
    store_drafts(con, drafts)
    return drafts


STATUSES = ("draft", "quarantined", "rejected")


def export_drafts(
    con: sqlite3.Connection, out: Path, statuses: Iterable[str] = STATUSES
) -> dict[str, int]:
    """Write drafts as files for review: `out/<status>/<path under kb/>`, plus
    `out/<status>/_reasons.md` listing why each one has that status. Returns files per status."""
    wanted = list(statuses)
    counts = dict.fromkeys(wanted, 0)
    reasons: dict[str, list[str]] = {s: [] for s in wanted}
    rows = con.execute(
        "SELECT status, rel_path, reasons, text, subject FROM drafts ORDER BY status, rel_path"
    ).fetchall()
    for status, rel, why, text, subject in rows:
        if status not in counts:
            continue
        target = out / status / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
        counts[status] += 1
        listed = "; ".join(json.loads(why)) or "-"
        reasons[status].append(f"| `{rel}` | {subject} | {listed} |")
    for status, lines in reasons.items():
        if lines:
            header = [f"# {status} drafts ({len(lines)})", "", "| File | Candidate | Reasons |",
                      "|---|---|---|"]  # fmt: skip
            (out / status / "_reasons.md").write_text(
                "\n".join(header + lines) + "\n", encoding="utf-8", newline="\n"
            )
    return counts


def reprocess(con: sqlite3.Connection, batch_id: int, kb_root: Path) -> tuple[int, list[Draft]]:
    """Re-check a collected batch's stored answers and rebuild its drafts ($0, offline).
    Returns (valid answers, drafts)."""
    outcomes = revalidate_batch(con, batch_id, TriageOutput)
    return sum(o.output is not None for o in outcomes), drafts_from_outcomes(con, outcomes, kb_root)


def collected_batches(con: sqlite3.Connection) -> list[int]:
    return [
        r[0]
        for r in con.execute(
            "SELECT id FROM llm_batches WHERE task = ? AND state = 'collected' ORDER BY id", (TASK,)
        )
    ]
