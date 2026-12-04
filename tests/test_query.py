"""kbcore.query over the mini KB index (docs/03 §3.4, docs/10 M3-1..M3-6)."""

import datetime as dt
import itertools
import shutil
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from kbcore.query import (
    FUZZY_THRESHOLD,
    IndexVersionError,
    KbIndex,
    NotFoundError,
    QueryError,
    fts_query,
    normalise_term,
)

# ------------------------------------------------------------------------------------ helpers


def test_normalise_and_fts_query() -> None:
    assert normalise_term("  Pub-Sub_Messaging ") == "pub sub messaging"
    assert fts_query("How do I cache the results?") == '"cache" OR "results"'
    assert fts_query("the") == '"the"', "a query of only stopwords keeps them"
    assert fts_query("  ?! ") is None
    assert fts_query('x" OR 1') == '"x" OR "1"', "FTS syntax in user input is neutralised"
    assert fts_query("thanh toán") == '"thanh" OR "toán"'


def test_index_is_read_only(mini_index: KbIndex) -> None:
    with pytest.raises(sqlite3.OperationalError):
        mini_index._con.execute("DELETE FROM entries")


def test_schema_version_mismatch(mini_kb: Path, tmp_path: Path) -> None:
    from kbcore.build import build_all

    path = build_all(mini_kb, tmp_path / "out").index_path
    old = tmp_path / "old.sqlite"
    shutil.copy(path, old)
    con = sqlite3.connect(old)
    con.execute("UPDATE meta SET value='0' WHERE key='schema_version'")
    con.commit()
    con.close()
    with pytest.raises(IndexVersionError):
        KbIndex.open(old)


# ------------------------------------------------------------------------------- tree / get


def test_tree_root_and_kinds(mini_index: KbIndex) -> None:
    root = mini_index.tree().node
    assert [c.path for c in root.children] == ["components", "concepts"]
    assert root.entry_count == 5
    assert [c.entry_count for c in root.children] == [2, 3]
    concepts = mini_index.tree("concepts").node
    assert [c.path for c in concepts.children] == ["concepts/distributed", "concepts/pattern"]
    assert [e.id for e in concepts.children[1].entries] == ["cache-aside", "reconcile"]


def test_tree_depth_and_facets(mini_index: KbIndex) -> None:
    shallow = mini_index.tree("components", depth=1).node
    assert [c.path for c in shallow.children] == ["components/data"]
    assert shallow.children[0].children == []
    deep = mini_index.tree("components", depth=2).node
    kv = deep.children[0].children[0]
    assert kv.path == "components/data/kv"
    # reviewed entries first at the same level
    assert [e.id for e in kv.entries] == ["cachey", "storey"]
    result = mini_index.tree("components/data/kv")
    assert result.facets["persistence"] == ["none", "snapshot"]
    assert "delivery_model" in result.facets, "inherited from '*'"
    assert mini_index.tree("concepts/pattern").facets == {}


def test_tree_rejects_bad_paths(mini_index: KbIndex) -> None:
    with pytest.raises(QueryError, match="did you mean data/kv"):
        mini_index.tree("components/data/kvv")
    with pytest.raises(QueryError, match="must start with"):
        mini_index.tree("data")


def test_get_whole_entry(mini_index: KbIndex) -> None:
    got = mini_index.get("cachey")
    assert got.entry.level == "stub" and got.entry.reviewed is True
    assert got.entry.as_of == dt.date(2026, 11, 30), "newest source date"
    assert got.aliases == ["Cachey DB"], "aliases keep their original case"
    assert got.tags == ["cache-aside", "idempotency"], "alias tags resolve to concept ids"
    assert got.related == {"alternative": ["storey"], "link": ["cache-aside"]}
    assert got.facets == {
        "delivery_model": ["self_hosted"],
        "persistence": ["snapshot"],
    }
    assert got.links == {"homepage": "https://cachey.example/"}
    assert [p.retrieved for p in got.provenance] == [dt.date(2026, 11, 30), dt.date(2026, 10, 1)]
    assert [s.name for s in got.sections] == ["What it is"]
    assert got.missing_sections == []


def test_get_sections_and_grounding(mini_index: KbIndex) -> None:
    got = mini_index.get("idempotency", sections=["definition", "Choose when"])
    assert [s.name for s in got.sections] == ["Definition"]
    assert got.available_sections == ["Definition"]
    assert got.missing_sections == ["Choose when"]
    assert got.entry.as_of is None, "no dated sources"
    assert got.concept_type == "principle"
    prov = got.provenance[0]
    assert prov.type == "grounding" and prov.label == "standard:RFC 9110 9.2.2"
    aside = mini_index.get("cache-aside", sections=[])
    assert aside.sections == []
    assert aside.provenance[0].label == "source:catalog-a / Cache-Aside"


def test_get_unknown_id_suggests(mini_index: KbIndex) -> None:
    with pytest.raises(NotFoundError) as err:
        mini_index.get("cachy")
    assert err.value.suggestions == ["cachey"]


# ---------------------------------------------------------------------------------------- tag


def test_tag_exact_alias(mini_index: KbIndex) -> None:
    res = mini_index.tag("Lazy-Loading Cache")
    assert (res.match, res.score) == ("exact", 100.0)
    assert res.entry is not None and res.entry.id == "cache-aside"
    # cachey is tagged with cache-aside
    assert [(g.category, [e.id for e in g.entries]) for g in res.tagged] == [
        ("data/kv", ["cachey"])
    ]
    related = {(n.relation, n.direction, n.entry.id) for n in res.related}
    assert ("often-with", "out", "idempotency") in related
    assert ("link", "in", "cachey") in related


def test_tag_fuzzy_and_miss(mini_index: KbIndex) -> None:
    res = mini_index.tag("idempotancy")
    assert res.match == "fuzzy" and res.score >= FUZZY_THRESHOLD
    assert res.entry is not None and res.entry.id == "idempotency"
    assert res.matched_term == "idempotency"
    miss = mini_index.tag("kubernetes")
    assert miss.match == "none" and miss.entry is None and miss.tagged == []
    near = mini_index.tag("idempotence key")
    assert near.entry is not None and near.entry.id == "idempotency"
    assert mini_index.tag("   ").match == "none"


def test_tag_component_alias(mini_index: KbIndex) -> None:
    res = mini_index.tag("cachey db")
    assert res.entry is not None and res.entry.id == "cachey" and res.entry.kind == "component"
    assert res.tagged == []


# ------------------------------------------------------------------------------------- search


def test_search_ranks_by_bm25(mini_index: KbIndex) -> None:
    hits = mini_index.search("in-memory key value store").hits
    assert hits[0].entry.id == "cachey"
    assert {h.entry.id for h in hits} >= {"cachey", "storey"}
    assert all(a.score >= b.score for a, b in itertools.pairwise(hits))
    assert mini_index.search("storey").hits[0].entry.id == "storey", "name column wins"
    assert mini_index.search("zzzz").hits == []


def test_search_filters(mini_index: KbIndex) -> None:
    def ids(**kw: Any) -> list[str]:
        return [h.entry.id for h in mini_index.search(**kw).hits]

    assert ids(query="cache", kind="concept") == ["cache-aside"]
    assert set(ids(query="store", category="data")) == {"cachey", "storey"}
    assert set(ids(query="store", category="components/data/kv")) == {"cachey", "storey"}
    assert ids(query="store", facets={"persistence": "snapshot"}) == ["cachey"]
    assert set(ids(facets={"delivery_model": ["managed", "self_hosted"]})) == {"cachey", "storey"}
    assert ids(tags=["idempotency key"]) == ["cachey"], "tag aliases resolve"
    assert ids(category="pattern") == ["cache-aside", "reconcile"], "filter-only listing"
    assert ids(query="") == []
    assert len(mini_index.search("store cache", limit=1).hits) == 1


def test_search_rejects_bad_filters(mini_index: KbIndex) -> None:
    with pytest.raises(QueryError, match="unknown facet 'colour'"):
        mini_index.search("x", facets={"colour": "red"})
    with pytest.raises(QueryError, match="allowed: none, snapshot"):
        mini_index.search("x", category="data/kv", facets={"persistence": "tape"})
    with pytest.raises(QueryError, match="unknown tag"):
        mini_index.search("x", tags=["kubernetes"])
    with pytest.raises(QueryError, match="kind"):
        mini_index.search("x", kind="service")
    with pytest.raises(QueryError, match="unknown category"):
        mini_index.search("x", category="queues")


# ------------------------------------------------------------------------- compare / match


def test_compare(mini_index: KbIndex) -> None:
    res = mini_index.compare(["storey", "cachey"])
    assert res.facets == ["delivery_model", "persistence"]
    assert [r.entry.id for r in res.rows] == ["storey", "cachey"], "keeps the requested order"
    assert res.rows[0].facets == {"delivery_model": ["managed", "self_hosted"], "persistence": []}
    only = mini_index.compare(["cachey"], facets=["persistence"])
    assert only.rows[0].facets == {"persistence": ["snapshot"]}
    with pytest.raises(NotFoundError):
        mini_index.compare(["cachey", "nope"])
    with pytest.raises(QueryError):
        mini_index.compare([])


def test_match_hard_and_soft(mini_index: KbIndex) -> None:
    res = mini_index.match("data/kv", must={"persistence": ["snapshot"]})
    assert [c.entry.id for c in res.candidates] == ["cachey"]
    assert [(x.id, x.failed) for x in res.excluded] == [("storey", ["persistence"])]

    soft = mini_index.match("data", prefer={"delivery_model": "managed", "persistence": "snapshot"})
    assert [(c.entry.id, c.score) for c in soft.candidates] == [("cachey", 0.5), ("storey", 0.5)]
    assert soft.candidates[1].matched == {"delivery_model": ["managed"]}
    assert soft.candidates[1].unmet == ["persistence"]

    mixed = mini_index.match(
        "data/kv", must={"delivery_model": "self_hosted"}, prefer={"delivery_model": "managed"}
    )
    assert [(c.entry.id, c.score) for c in mixed.candidates] == [("storey", 1.0), ("cachey", 0.0)]

    with pytest.raises(QueryError):
        mini_index.match("data/kv", must={"persistence": "tape"})
    with pytest.raises(QueryError):
        mini_index.match("pattern")


# ------------------------------------------------------------------------------------ related


def test_related(mini_index: KbIndex) -> None:
    res = mini_index.related("cachey")
    edges = [(n.relation, n.direction, n.entry.id) for n in res.neighbours]
    assert edges == [
        ("tag", "out", "cache-aside"),
        ("tag", "out", "idempotency"),
        ("alternative", "out", "storey"),
        ("link", "out", "cache-aside"),
        ("link", "in", "storey"),
    ]
    only = mini_index.related("storey", relation="alternative")
    assert [(n.direction, n.entry.id) for n in only.neighbours] == [("in", "cachey")]
    with pytest.raises(QueryError, match="unknown relation"):
        mini_index.related("cachey", relation="likes")
    with pytest.raises(NotFoundError):
        mini_index.related("nope")


# ------------------------------------------------------------------------------ M3-6 schema


def _entry_dicts(node: object) -> list[dict[str, Any]]:
    """Every entry summary in a JSON-like result (dicts with id + kind + abstract)."""
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if {"id", "kind", "abstract"} <= node.keys():
            found.append(node)
        for value in node.values():
            found += _entry_dicts(value)
    elif isinstance(node, list):
        for value in node:
            found += _entry_dicts(value)
    return found


def test_every_result_carries_trust_fields(mini_index: KbIndex) -> None:
    """M3-6: each query function returns the build id, and every entry it embeds is a full
    summary (not a bare id), so agents always see level, reviewed and as_of."""
    results = [
        mini_index.tree(depth=3),
        mini_index.get("cachey"),
        mini_index.tag("cache-aside"),
        mini_index.search("cache store"),
        mini_index.compare(["cachey", "storey"]),
        mini_index.match("data/kv"),
        mini_index.related("cache-aside"),
    ]
    for result in results:
        data = result.model_dump(mode="json")
        assert data["build_id"] == mini_index.build_id, type(result).__name__
        entries = _entry_dicts(data)
        assert entries, type(result).__name__
        for e in entries:
            assert {"level", "reviewed", "as_of"} <= e.keys(), (type(result).__name__, e)


def test_pages(mini_index: KbIndex) -> None:
    entry = mini_index.page("components/data/kv/cachey.md")
    assert entry.startswith("---\nid: cachey\n"), "entry files are served as written"
    assert "- [cachey](cachey.md)" in mini_index.page("/components/data/kv/")
    assert mini_index.build_id in mini_index.page("llms.txt")
    with pytest.raises(NotFoundError):
        mini_index.page("components/data/kv/../../../etc/passwd")
    with pytest.raises(NotFoundError):
        mini_index.page("")
