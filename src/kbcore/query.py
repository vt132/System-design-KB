"""Read-only queries over kb.sqlite: the seven retrieval functions behind the MCP tools.

See docs/03 §3.4. Everything here is deterministic and makes no network or LLM calls. Every
result carries the index `build_id`, and every entry in a result carries `level`, `reviewed` and
`as_of` (M3-6), so a calling agent can judge how far to trust it.
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from rapidfuzz import fuzz, process

from kbcore.index import SCHEMA_VERSION
from kbcore.models import FacetValue

__all__ = [
    "BM25_WEIGHTS",
    "FUZZY_THRESHOLD",
    "RELATIONS",
    "CompareResult",
    "EntryResult",
    "EntrySummary",
    "IndexVersionError",
    "KbIndex",
    "MatchResult",
    "NotFoundError",
    "QueryError",
    "RelatedResult",
    "SearchResult",
    "TagResult",
    "TreeResult",
]

# bm25() weights for the entries_fts columns: entry_id (unindexed), name, aliases, abstract,
# keywords, body. Tune only against the `dev` split of evals/queries.yaml (docs/09 §9.6).
BM25_WEIGHTS = (0.0, 10.0, 8.0, 4.0, 2.0, 1.0)
# Minimum rapidfuzz `ratio` (0-100) for a fuzzy tag match. `ratio` is strict on purpose:
# looser scorers matched unrelated terms (see .agents/memory/learnings.md).
FUZZY_THRESHOLD = 85.0
MatchKind = Literal["exact", "fuzzy", "none"]
Direction = Literal["out", "in"]
RELATIONS = ("tag", "requires", "often-with", "contrasts", "alternative", "link")
LEVEL_RANK = {"curated": 2, "card": 1, "stub": 0}
KIND_ROOTS = {"components": "component", "concepts": "concept"}
MAX_LIMIT = 50
MAX_DEPTH = 5

# Function words dropped from free-text queries so BM25 ranks on content words.
_STOPWORD_TEXT = """
    a an and are as at be by can do does for from how i in into is it its me my of on or our so
    that the their them then there these this to us use using want we what when where which who
    why will with without you your
"""
STOPWORDS = frozenset(_STOPWORD_TEXT.split())
_TOKEN = re.compile(r"\w+", re.UNICODE)
_SEPARATORS = re.compile(r"[\s_\-]+")


def _did_you_mean(suggestions: Sequence[str]) -> str:
    return f"; did you mean {', '.join(suggestions)}?" if suggestions else ""


def _suggest(term: str, choices: Sequence[str], cutoff: float) -> list[str]:
    """Up to three close matches by rapidfuzz `ratio`, best first."""
    found = process.extract(term, choices, scorer=fuzz.ratio, limit=3, score_cutoff=cutoff)
    return [c[0] for c in found]


def _marks(n: int) -> str:
    """SQL placeholders for an IN (...) list of n values."""
    return ",".join("?" * n)


class QueryError(ValueError):
    """The request is invalid (unknown facet, category, relation, ...). The message says why."""


class NotFoundError(QueryError):
    """An entry id does not exist. `suggestions` lists close ids, if any."""

    def __init__(self, entry_id: str, suggestions: Sequence[str] = ()) -> None:
        super().__init__(f"no entry with id '{entry_id}'{_did_you_mean(suggestions)}")
        self.entry_id = entry_id
        self.suggestions = list(suggestions)


class IndexVersionError(Exception):
    """kb.sqlite was built with a different schema version; rebuild it with `kb build`."""


# ------------------------------------------------------------------------------- result models


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True)


class EntrySummary(_Model):
    id: str
    kind: Literal["component", "concept"]
    category: str
    level: Literal["stub", "card", "curated"]
    reviewed: bool
    as_of: dt.date | None
    abstract: str


class Provenance(_Model):
    type: Literal["source", "grounding"]
    url: str
    retrieved: dt.date | None = None
    label: str | None = None


class Section(_Model):
    name: str
    text: str


class EntryResult(_Model):
    build_id: str
    entry: EntrySummary
    aliases: list[str]
    concept_type: str | None
    latest_version: str | None
    facets: dict[str, list[str]]
    tags: list[str]
    related: dict[str, list[str]]  # outgoing edges by relation (tags excluded)
    links: dict[str, str]
    provenance: list[Provenance]
    sections: list[Section]
    available_sections: list[str]
    missing_sections: list[str]


class TreeNode(_Model):
    path: str  # "components/data/kv", "concepts/pattern", "components", or "" for the root
    title: str
    abstract: str
    entry_count: int  # entries in this node and everything below it
    children: list[TreeNode] = Field(default_factory=list)
    entries: list[EntrySummary] = Field(default_factory=list)


class TreeResult(_Model):
    build_id: str
    node: TreeNode
    facets: dict[str, list[str]] = Field(default_factory=dict)  # component categories only


class TaggedGroup(_Model):
    category: str
    entries: list[EntrySummary]


class Neighbour(_Model):
    relation: str
    direction: Literal["out", "in"]
    entry: EntrySummary


class TagResult(_Model):
    build_id: str
    term: str
    match: Literal["exact", "fuzzy", "none"]
    score: float  # 100 for exact matches
    matched_term: str | None
    entry: EntrySummary | None
    related: list[Neighbour]
    tagged: list[TaggedGroup]  # entries tagged with the concept, grouped by category
    suggestions: list[str]  # other close terms, for "none" or ambiguous fuzzy matches


class SearchHit(_Model):
    entry: EntrySummary
    score: float


class SearchResult(_Model):
    build_id: str
    query: str
    hits: list[SearchHit]


class CompareRow(_Model):
    entry: EntrySummary
    latest_version: str | None
    facets: dict[str, list[str]]


class CompareResult(_Model):
    build_id: str
    facets: list[str]
    rows: list[CompareRow]


class MatchCandidate(_Model):
    entry: EntrySummary
    score: float  # share of `prefer` constraints met, 0-1 (1 when there are none)
    matched: dict[str, list[str]]
    unmet: list[str]


class Excluded(_Model):
    id: str
    failed: list[str]  # `must` facets the entry does not meet


class MatchResult(_Model):
    build_id: str
    category: str
    candidates: list[MatchCandidate]
    excluded: list[Excluded]


class RelatedResult(_Model):
    build_id: str
    id: str
    neighbours: list[Neighbour]


# ------------------------------------------------------------------------------------- helpers


def normalise_term(term: str) -> str:
    """Lowercase and treat runs of spaces, '-' and '_' as one space: 'Pub-Sub' == 'pub sub'."""
    return _SEPARATORS.sub(" ", term.strip().lower()).strip()


def fts_query(text: str) -> str | None:
    """Turn free text into an FTS5 OR-query of quoted tokens, or None if nothing is left."""
    tokens = [t for t in _TOKEN.findall(text.lower()) if t != "_"]
    content = [t for t in tokens if t not in STOPWORDS] or tokens
    unique = list(dict.fromkeys(content))
    return " OR ".join(f'"{t}"' for t in unique) if unique else None


def _as_list(value: FacetValue) -> list[str]:
    return list(value) if isinstance(value, list) else [value]


def _strip_root(category: str) -> str:
    category = category.strip().strip("/")
    for root in KIND_ROOTS:
        if category == root:
            return ""
        category = category.removeprefix(root + "/")
    return category


_SUMMARY_COLS = "e.id, e.kind, e.category, e.level, e.reviewed, e.as_of, e.abstract"


def _date(value: Any) -> dt.date | None:
    return dt.date.fromisoformat(value) if isinstance(value, str) else None


def _summary(row: Sequence[Any]) -> EntrySummary:
    return EntrySummary(
        id=row[0],
        kind=row[1],
        category=row[2],
        level=row[3],
        reviewed=bool(row[4]),
        as_of=_date(row[5]),
        abstract=row[6],
    )


def _rank_key(s: EntrySummary) -> tuple[int, int, str]:
    return (-LEVEL_RANK[s.level], -int(s.reviewed), s.id)


# --------------------------------------------------------------------------------------- index


class KbIndex:
    """A read-only handle on kb.sqlite. Cheap to keep open; safe to share across threads."""

    def __init__(self, con: sqlite3.Connection) -> None:
        self._con = con
        meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
        if meta.get("schema_version") != SCHEMA_VERSION:
            raise IndexVersionError(
                f"index schema {meta.get('schema_version')!r}, expected {SCHEMA_VERSION!r}: "
                "rebuild it with `kb build`"
            )
        self.build_id: str = meta["build_id"]
        self._terms: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
        rows = con.execute(
            "SELECT a.term, a.entry_id, a.display, e.kind FROM aliases a "
            "JOIN entries e ON e.id = a.entry_id ORDER BY a.term, a.entry_id"
        ).fetchall()
        for term, entry_id, display, kind in rows:
            self._terms[normalise_term(term)].append((entry_id, kind, display))

    @classmethod
    def open(cls, path: Path) -> KbIndex:
        if not path.is_file():
            raise FileNotFoundError(f"{path}: no index; run `kb build` first")
        uri = path.resolve().as_uri() + "?mode=ro"
        con = sqlite3.connect(uri, uri=True, check_same_thread=False)
        try:
            return cls(con)
        except Exception:
            con.close()
            raise

    def close(self) -> None:
        self._con.close()

    def __enter__(self) -> KbIndex:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    # ------------------------------------------------------------------------ shared lookups

    def _q(self, sql: str, params: Iterable[object] = ()) -> list[tuple[Any, ...]]:
        return self._con.execute(sql, tuple(params)).fetchall()

    def _summaries(self, ids: Iterable[str]) -> dict[str, EntrySummary]:
        ids = list(dict.fromkeys(ids))
        if not ids:
            return {}
        rows = self._q(
            f"SELECT {_SUMMARY_COLS} FROM entries e WHERE e.id IN ({_marks(len(ids))})", ids
        )
        return {s.id: s for s in map(_summary, rows)}

    def _require(self, entry_id: str) -> EntrySummary:
        found = self._summaries([entry_id]).get(entry_id)
        if found is None:
            ids = [str(r[0]) for r in self._q("SELECT id FROM entries")]
            raise NotFoundError(entry_id, _suggest(entry_id, ids, cutoff=70))
        return found

    def _facets_of(self, ids: Sequence[str]) -> dict[str, dict[str, list[str]]]:
        out: dict[str, dict[str, list[str]]] = {i: {} for i in ids}
        if not ids:
            return out
        rows = self._q(
            f"SELECT entry_id, name, value FROM facets WHERE entry_id IN ({_marks(len(ids))}) "
            "ORDER BY entry_id, name, value",
            ids,
        )
        for entry_id, name, value in rows:
            out[str(entry_id)].setdefault(str(name), []).append(str(value))
        return out

    def _category(self, kind: str | None, category: str) -> tuple[str, str]:
        """Validate a category filter; return (kind, path without the kind root)."""
        path = _strip_root(category)
        raw = category.strip().strip("/").split("/", 1)[0]
        kind = KIND_ROOTS.get(raw, kind)
        kinds = [kind] if kind else ["component", "concept"]
        for k in kinds:
            if self._q("SELECT 1 FROM categories WHERE kind=? AND path=?", (k, path)):
                return k, path
        known = [str(r[0]) for r in self._q("SELECT path FROM categories ORDER BY path")]
        hint = _did_you_mean(_suggest(path, known, cutoff=60))
        raise QueryError(f"unknown category '{category}'{hint}")

    def facet_vocab(self, category: str) -> dict[str, list[str]]:
        """Facet names and allowed values for a component category (with inherited facets)."""
        _, path = self._category("component", category)
        out: dict[str, list[str]] = {}
        for name, value in self._q(
            "SELECT name, value FROM facet_values WHERE category=? ORDER BY name, value", (path,)
        ):
            out.setdefault(str(name), []).append(str(value))
        return out

    def _check_facets(self, category: str | None, facets: Mapping[str, FacetValue]) -> None:
        """Facets must exist somewhere in the category's subtree (or anywhere, with none)."""
        if category:
            sql = (
                "SELECT DISTINCT name, value FROM facet_values "
                "WHERE category = ? OR category LIKE ? || '/%'"
            )
            params = [category, category]
        else:
            sql, params = "SELECT DISTINCT name, value FROM facet_values", []
        allowed: dict[str, set[str]] = defaultdict(set)
        for name, value in self._q(sql, params):
            allowed[str(name)].add(str(value))
        for name, value in facets.items():
            if name not in allowed:
                names = ", ".join(sorted(allowed))
                raise QueryError(f"unknown facet '{name}'; facets here: {names}")
            bad = [v for v in _as_list(value) if v not in allowed[name]]
            if bad:
                values = ", ".join(sorted(allowed[name]))
                raise QueryError(f"facet '{name}' has no value {bad[0]!r}; allowed: {values}")

    # ----------------------------------------------------------------------------------- tree

    def tree(self, path: str = "", depth: int = 1) -> TreeResult:
        """Browse the category tree. `path` is "", "components", "concepts" or e.g.
        "components/data/kv". Each node lists its own entries; `depth` is how many levels of
        subcategories to include. Empty categories are hidden."""
        depth = max(1, min(depth, MAX_DEPTH))
        path = path.strip().strip("/")
        cats = self._q("SELECT kind, path, parent, title, abstract FROM categories")
        rows = self._q(f"SELECT {_SUMMARY_COLS} FROM entries e ORDER BY e.id")
        direct: dict[tuple[str, str], list[EntrySummary]] = defaultdict(list)
        count: dict[tuple[str, str], int] = defaultdict(int)
        for s in map(_summary, rows):
            direct[(s.kind, s.category)].append(s)
            parts = s.category.split("/")
            for i in range(len(parts) + 1):
                count[(s.kind, "/".join(parts[:i]))] += 1
        info = {(str(k), str(p)): (str(t), str(a)) for k, p, _, t, a in cats}
        children: dict[tuple[str, str], list[str]] = defaultdict(list)
        for k, p, parent, _, _ in cats:
            children[(str(k), str(parent or ""))].append(str(p))

        def node(kind: str, cat: str, levels: int) -> TreeNode:
            root = f"{kind}s"
            title, abstract = info.get((kind, cat), (root.capitalize(), ""))
            kids = sorted(c for c in children[(kind, cat)] if count[(kind, c)])
            return TreeNode(
                path=f"{root}/{cat}" if cat else root,
                title=title,
                abstract=abstract,
                entry_count=count[(kind, cat)],
                children=[node(kind, c, levels - 1) for c in kids] if levels > 0 else [],
                entries=sorted(direct[(kind, cat)], key=_rank_key),
            )

        facets: dict[str, list[str]] = {}
        if not path:
            kids = [node(k, "", depth - 1) for k in ("component", "concept")]
            top = TreeNode(
                path="",
                title="System Design KB",
                abstract="Components (technologies, products, services) and concepts (patterns, "
                "principles, techniques).",
                entry_count=sum(c.entry_count for c in kids),
                children=kids,
            )
        else:
            root = path.split("/", 1)[0]
            if root not in KIND_ROOTS:
                raise QueryError(f"tree path must start with 'components' or 'concepts': {path!r}")
            kind, cat = (KIND_ROOTS[root], "") if path == root else self._category(None, path)
            top = node(kind, cat, depth)
            if kind == "component" and cat:
                facets = self.facet_vocab(cat)
        return TreeResult(build_id=self.build_id, node=top, facets=facets)

    # ------------------------------------------------------------------------------------ get

    def get(self, entry_id: str, sections: Sequence[str] | None = None) -> EntryResult:
        """A whole entry, or only the named sections (case-insensitive)."""
        summary = self._require(entry_id)
        row = self._q("SELECT concept_type, latest_version FROM entries WHERE id=?", (entry_id,))[0]
        aliases = [
            str(r[0])
            for r in self._q(
                "SELECT display FROM aliases WHERE entry_id=? AND is_id=0 ORDER BY term",
                (entry_id,),
            )
        ]
        out_edges: dict[str, list[str]] = defaultdict(list)
        for dst, rel in self._q(
            "SELECT dst, relation FROM edges WHERE src=? ORDER BY relation, dst", (entry_id,)
        ):
            out_edges[str(rel)].append(str(dst))
        tags = out_edges.pop("tag", [])
        all_sections = [
            Section(name=str(n), text=str(t))
            for n, t in self._q(
                "SELECT name, text FROM sections WHERE entry_id=? ORDER BY ord", (entry_id,)
            )
        ]
        names = [s.name for s in all_sections]
        missing: list[str] = []
        chosen = all_sections
        if sections is not None:
            wanted = {w.strip().lower() for w in sections}
            chosen = [s for s in all_sections if s.name.lower() in wanted]
            have = {n.lower() for n in names}
            missing = [w for w in sections if w.strip().lower() not in have]
        provenance = [
            Provenance(type=t, url=u, retrieved=_date(r), label=lab)
            for t, u, r, lab in self._q(
                "SELECT type, url, retrieved, label FROM provenance WHERE entry_id=? ORDER BY ord",
                (entry_id,),
            )
        ]
        return EntryResult(
            build_id=self.build_id,
            entry=summary,
            aliases=aliases,
            concept_type=str(row[0]) if row[0] is not None else None,
            latest_version=str(row[1]) if row[1] is not None else None,
            facets=self._facets_of([entry_id])[entry_id],
            tags=tags,
            related=dict(out_edges),
            links={
                str(n): str(u)
                for n, u in self._q(
                    "SELECT name, url FROM links WHERE entry_id=? ORDER BY name", (entry_id,)
                )
            },
            provenance=provenance,
            sections=chosen,
            available_sections=names,
            missing_sections=missing,
        )

    # ------------------------------------------------------------------------------------ tag

    def resolve(self, term: str) -> tuple[str | None, MatchKind, float, str | None, list[str]]:
        """(entry id, match kind, score, matched term, other suggestions). Concepts win ties."""
        norm = normalise_term(term)
        if not norm:
            return None, "none", 0.0, None, []

        def pick(cands: list[tuple[str, str, str]]) -> str:
            concepts = sorted(c[0] for c in cands if c[1] == "concept")
            return concepts[0] if concepts else sorted(c[0] for c in cands)[0]

        if norm in self._terms:
            return pick(self._terms[norm]), "exact", 100.0, norm, []
        found = process.extract(norm, list(self._terms), scorer=fuzz.ratio, limit=5)
        good = [(t, s) for t, s, _ in found if s >= FUZZY_THRESHOLD]
        others = [t for t, s, _ in found if s >= FUZZY_THRESHOLD - 20]
        if not good:
            return None, "none", 0.0, None, others[:3]
        best, score = good[0]
        return (
            pick(self._terms[best]),
            "fuzzy",
            round(float(score), 1),
            best,
            [t for t in others if t != best][:3],
        )

    def tag(self, term: str) -> TagResult:
        """Resolve a keyword or alias (exact, then fuzzy) to an entry, its graph neighbours and,
        for a concept, the entries tagged with it grouped by category."""
        entry_id, how, score, matched, suggestions = self.resolve(term)
        if entry_id is None:
            return TagResult(
                build_id=self.build_id,
                term=term,
                match="none",
                score=0.0,
                matched_term=None,
                entry=None,
                related=[],
                tagged=[],
                suggestions=suggestions,
            )
        neighbours = self.related(entry_id).neighbours
        tagged_by: dict[str, list[EntrySummary]] = defaultdict(list)
        related: list[Neighbour] = []
        for n in neighbours:
            if n.relation == "tag" and n.direction == "in":
                tagged_by[n.entry.category].append(n.entry)
            else:
                related.append(n)
        return TagResult(
            build_id=self.build_id,
            term=term,
            match=how,
            score=score,
            matched_term=matched,
            entry=self._summaries([entry_id])[entry_id],
            related=related,
            tagged=[
                TaggedGroup(category=c, entries=sorted(es, key=_rank_key))
                for c, es in sorted(tagged_by.items())
            ],
            suggestions=suggestions,
        )

    # --------------------------------------------------------------------------------- search

    def _filter_sql(
        self,
        kind: str | None,
        category: str | None,
        tags: Sequence[str] | None,
        facets: Mapping[str, FacetValue] | None,
    ) -> tuple[list[str], list[object], str | None]:
        where: list[str] = []
        params: list[object] = []
        cat_path: str | None = None
        if kind is not None:
            if kind not in ("component", "concept"):
                raise QueryError(f"kind must be 'component' or 'concept', not {kind!r}")
            where.append("e.kind = ?")
            params.append(kind)
        if category:
            kind_found, cat_path = self._category(kind, category)
            where.append("e.kind = ? AND (e.category = ? OR e.category LIKE ? || '/%')")
            params += [kind_found, cat_path, cat_path]
        for t in tags or []:
            concept, how, *_ = self.resolve(t)
            if concept is None or how != "exact":
                raise QueryError(f"unknown tag '{t}'; resolve it with kb_tag first")
            where.append(
                "EXISTS (SELECT 1 FROM edges g WHERE g.src = e.id AND g.dst = ? "
                "AND g.relation = 'tag')"
            )
            params.append(concept)
        if facets:
            self._check_facets(cat_path if kind != "concept" else None, facets)
            for name, value in sorted(facets.items()):
                values = _as_list(value)
                where.append(
                    "EXISTS (SELECT 1 FROM facets f WHERE f.entry_id = e.id AND f.name = ? "
                    f"AND f.value IN ({_marks(len(values))}))"
                )
                params += [name, *values]
        return where, params, cat_path

    def search(
        self,
        query: str = "",
        *,
        kind: str | None = None,
        category: str | None = None,
        tags: Sequence[str] | None = None,
        facets: Mapping[str, FacetValue] | None = None,
        limit: int = 10,
    ) -> SearchResult:
        """BM25 full-text search with optional filters. Filters are hard: kind, category (with
        subcategories), tags (all must apply), facets (all names must match; a list = any of).
        With no query text, returns every entry that passes the filters."""
        limit = max(1, min(limit, MAX_LIMIT))
        where, params, _ = self._filter_sql(kind, category, tags, facets)
        match = fts_query(query)
        if match:
            cond = " AND ".join(["entries_fts MATCH ?", *where])
            w = ", ".join(str(x) for x in BM25_WEIGHTS)
            rows = self._q(
                f"SELECT {_SUMMARY_COLS}, -bm25(entries_fts, {w}) AS score "
                "FROM entries_fts JOIN entries e ON e.id = entries_fts.entry_id "
                f"WHERE {cond} ORDER BY score DESC, e.id LIMIT ?",
                [match, *params, limit],
            )
            hits = [SearchHit(entry=_summary(r), score=round(float(r[7]), 4)) for r in rows]
        elif where:
            rows = self._q(
                f"SELECT {_SUMMARY_COLS} FROM entries e WHERE {' AND '.join(where)}", params
            )
            ranked = sorted(map(_summary, rows), key=_rank_key)[:limit]
            hits = [SearchHit(entry=s, score=0.0) for s in ranked]
        else:
            hits = []
        return SearchResult(build_id=self.build_id, query=query, hits=hits)

    # ------------------------------------------------------------------------ compare / match

    def compare(self, ids: Sequence[str], facets: Sequence[str] | None = None) -> CompareResult:
        """Side-by-side facet table for the given entries (frontmatter facts only)."""
        if not ids:
            raise QueryError("compare needs at least one id")
        if len(ids) > 10:
            raise QueryError("compare takes at most 10 ids")
        summaries = {i: self._require(i) for i in ids}
        values = self._facets_of(list(ids))
        names = (
            list(facets) if facets is not None else sorted({n for v in values.values() for n in v})
        )
        versions = dict(
            self._q(
                f"SELECT id, latest_version FROM entries WHERE id IN ({_marks(len(ids))})",
                ids,
            )
        )
        rows = [
            CompareRow(
                entry=summaries[i],
                latest_version=str(versions[i]) if versions.get(i) is not None else None,
                facets={n: values[i].get(n, []) for n in names},
            )
            for i in ids
        ]
        return CompareResult(build_id=self.build_id, facets=names, rows=rows)

    def match(
        self,
        category: str,
        must: Mapping[str, FacetValue] | None = None,
        prefer: Mapping[str, FacetValue] | None = None,
        limit: int = 10,
    ) -> MatchResult:
        """Rank the components in a category (and its subcategories) against facet constraints.
        `must` filters (a list = any of); `prefer` scores: the share of preferences met."""
        limit = max(1, min(limit, MAX_LIMIT))
        must, prefer = dict(must or {}), dict(prefer or {})
        _, path = self._category("component", category)
        self._check_facets(path, {**must, **prefer})
        rows = self._q(
            f"SELECT {_SUMMARY_COLS} FROM entries e WHERE e.kind = 'component' "
            "AND (e.category = ? OR e.category LIKE ? || '/%')",
            (path, path),
        )
        entries = {s.id: s for s in map(_summary, rows)}
        values = self._facets_of(sorted(entries))
        candidates: list[MatchCandidate] = []
        excluded: list[Excluded] = []
        for entry_id, summary in entries.items():
            have = values[entry_id]
            failed = [
                n for n, v in sorted(must.items()) if not set(_as_list(v)) & set(have.get(n, []))
            ]
            if failed:
                excluded.append(Excluded(id=entry_id, failed=failed))
                continue
            matched: dict[str, list[str]] = {}
            unmet: list[str] = []
            for name, want in sorted(prefer.items()):
                hit = sorted(set(_as_list(want)) & set(have.get(name, [])))
                if hit:
                    matched[name] = hit
                else:
                    unmet.append(name)
            score = len(matched) / len(prefer) if prefer else 1.0
            candidates.append(
                MatchCandidate(entry=summary, score=round(score, 4), matched=matched, unmet=unmet)
            )
        candidates.sort(key=lambda c: (-c.score, *_rank_key(c.entry)))
        return MatchResult(
            build_id=self.build_id,
            category=path,
            candidates=candidates[:limit],
            excluded=sorted(excluded, key=lambda x: x.id),
        )

    # ---------------------------------------------------------------------------------- pages

    def page(self, path: str) -> str:
        """Raw text of an entry file, a generated `_index.md` or `llms.txt`, by kb-relative path.
        A directory path ("components/data/") means its `_index.md`."""
        path = path.strip().lstrip("/")
        if path == "" or path.endswith("/"):
            path += "_index.md"
        rows = self._q("SELECT text FROM pages WHERE path = ?", (path,))
        if not rows:
            raise NotFoundError(path)
        return str(rows[0][0])

    # -------------------------------------------------------------------------------- related

    def related(self, entry_id: str, relation: str | None = None) -> RelatedResult:
        """Graph neighbours, outgoing ("out": this entry points at them) and incoming ("in")."""
        self._require(entry_id)
        if relation is not None and relation not in RELATIONS:
            raise QueryError(f"unknown relation '{relation}'; use one of {', '.join(RELATIONS)}")
        rel_sql, rel_params = ("AND relation = ?", [relation]) if relation else ("", [])
        edges: list[tuple[Direction, str, str]] = [
            ("out", str(d), str(r))
            for d, r in self._q(
                f"SELECT dst, relation FROM edges WHERE src = ? {rel_sql}", [entry_id, *rel_params]
            )
        ] + [
            ("in", str(s), str(r))
            for s, r in self._q(
                f"SELECT src, relation FROM edges WHERE dst = ? {rel_sql}", [entry_id, *rel_params]
            )
        ]
        summaries = self._summaries(e[1] for e in edges)
        neighbours = [
            Neighbour(relation=r, direction=d, entry=summaries[i])
            for d, i, r in sorted(edges, key=lambda e: (RELATIONS.index(e[2]), e[0] != "out", e[1]))
        ]
        return RelatedResult(build_id=self.build_id, id=entry_id, neighbours=neighbours)
