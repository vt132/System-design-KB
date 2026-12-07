"""Merge mentions from all sources into candidates by identity (docs/04 §4.3, docs/10 M5-5).

Identity, in priority order: GitHub repo -> Wikidata QID -> exact homepage (host + path).
- Repo and QID always merge mentions.
- A homepage merges only mentions that have no repo, and joins a repo group only when exactly
  one repo group uses that homepage. Vendors share homepages across products (cloud.google.com,
  apache.org), so a homepage alone must never merge two repos.
"""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from kbcore.query import normalise_term
from kbingest.harvest.base import Mention, homepage_id

SOURCE_ORDER = ("cncf", "wikidata", "awesome-selfhosted", "github")  # tie-break for names
MATURITY_RANK = {"graduated": 3, "incubating": 2, "sandbox": 1}


def latest_mentions(con: sqlite3.Connection) -> list[Mention]:
    """Mentions from each source's latest successful run (older ones are no longer listed)."""
    cols = list(Mention.model_fields)
    rows = con.execute(
        f"SELECT {', '.join('m.' + c for c in cols)} FROM mentions m JOIN "
        "(SELECT source, max(id) AS id FROM harvest_runs WHERE status = 'ok' GROUP BY source) r "
        "ON r.source = m.source AND r.id = m.run_id ORDER BY m.source, m.source_key"
    ).fetchall()
    return [Mention.model_validate(dict(zip(cols, r, strict=True))) for r in rows]


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def _ids(m: Mention) -> list[str]:
    ids = []
    if m.repo_url:
        ids.append("gh:" + m.repo_url.removeprefix("https://github.com/"))
    if m.wikidata_qid:
        ids.append("wd:" + m.wikidata_qid)
    if not m.repo_url and (h := homepage_id(m.homepage)):
        ids.append("web:" + h)
    return ids


@dataclass
class Group:
    key: str
    mentions: list[Mention] = field(default_factory=list)

    def most_common(self, attr: str) -> str | None:
        values = [getattr(m, attr) for m in self.mentions if getattr(m, attr)]
        return Counter(values).most_common(1)[0][0] if values else None

    @property
    def name(self) -> str:
        """A curated source's name that matches the repo (CNCF often lists the vendor: "Elastic"
        for elastic/elasticsearch), else the most common curated name, else by source order.
        GitHub names are only the repo slug ("server" for mariadb/server): used only when no
        other source names the candidate."""
        named = [m for m in self.mentions if m.source != "github"] or self.mentions
        repo = self.most_common("repo_url")
        slug = normalise_term(repo.rsplit("/", 1)[1]) if repo else None
        counts = Counter(m.name for m in named)
        order = {s: i for i, s in enumerate(SOURCE_ORDER)}
        return min(
            named,
            key=lambda m: (
                normalise_term(m.name) != slug,
                -counts[m.name],
                order.get(m.source, 99),
                m.name,
            ),
        ).name

    @property
    def sources(self) -> list[str]:
        return sorted({m.source for m in self.mentions})


def group_mentions(mentions: list[Mention]) -> list[Group]:
    uf = _UnionFind()
    keyed: list[tuple[Mention, list[str]]] = []
    for m in mentions:
        ids = _ids(m) or [f"name:{m.source}:{m.source_key}"]  # no identity: stays on its own
        for other in ids[1:]:
            uf.union(ids[0], other)
        uf.find(ids[0])
        keyed.append((m, ids))
    # A repo-less homepage joins the repo group that uses it, if that group is unique.
    repo_groups_by_home: dict[str, set[str]] = defaultdict(set)
    for m, ids in keyed:
        if m.repo_url and (h := homepage_id(m.homepage)):
            repo_groups_by_home[h].add(uf.find(ids[0]))
    for m, ids in keyed:
        h = homepage_id(m.homepage)
        if not m.repo_url and h:
            roots = {uf.find(r) for r in repo_groups_by_home.get(h, set())}
            if len(roots) == 1:
                uf.union(ids[0], roots.pop())
    groups: dict[str, list[Mention]] = defaultdict(list)
    all_ids: dict[str, list[str]] = defaultdict(list)
    for m, ids in keyed:
        root = uf.find(ids[0])
        groups[root].append(m)
        all_ids[root] += ids
    return [Group(_canonical(all_ids[r]), ms) for r, ms in sorted(groups.items())]


def _canonical(ids: list[str]) -> str:
    """Most-mentioned id of the best kind: gh > wd > web > name."""
    for prefix in ("gh:", "wd:", "web:", "name:"):
        found = Counter(i for i in ids if i.startswith(prefix))
        if found:
            best = max(found.values())
            return min(i for i, n in found.items() if n == best)
    raise ValueError("group without ids")  # pragma: no cover - every mention has one
