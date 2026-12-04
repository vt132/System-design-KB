"""Models (frontmatter schema) and loader (frontmatter split, sections, wikilinks)."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from kbcore.loader import find_wikilinks, load_kb, split_frontmatter, split_sections
from kbcore.models import ENTRY_ADAPTER, Component, Concept, GroundingItem, Status

BASE = {
    "id": "x-db",
    "kind": "component",
    "level": "stub",
    "reviewed": False,
    "category": "data/kv",
    "abstract": "A test component for the schema.",
}


def test_component_parses() -> None:
    entry = ENTRY_ADAPTER.validate_python({**BASE, "facets": {"license": ["MIT"]}})
    assert isinstance(entry, Component)
    assert entry.facets == {"license": ["MIT"]}


def test_unknown_field_rejected() -> None:
    with pytest.raises(ValidationError, match="Extra inputs"):
        ENTRY_ADAPTER.validate_python({**BASE, "colour": "red"})


@pytest.mark.parametrize("bad_id", ["X-DB", "x_db", "-x", "x--db"])
def test_bad_slug_rejected(bad_id: str) -> None:
    with pytest.raises(ValidationError):
        ENTRY_ADAPTER.validate_python({**BASE, "id": bad_id})


def test_concept_needs_concept_type() -> None:
    data = {**BASE, "kind": "concept", "category": "pattern"}
    with pytest.raises(ValidationError):
        ENTRY_ADAPTER.validate_python(data)
    entry = ENTRY_ADAPTER.validate_python({**data, "concept_type": "pattern"})
    assert isinstance(entry, Concept)


def test_status_version_number_becomes_string() -> None:
    status = Status.model_validate({"latest_version": 19.0, "as_of": "2026-12-04"})
    assert status.latest_version == "19.0"


def test_grounding_needs_exactly_one_kind() -> None:
    with pytest.raises(ValidationError, match="exactly one"):
        GroundingItem.model_validate({"url": "https://a.example/"})
    with pytest.raises(ValidationError, match="exactly one"):
        GroundingItem.model_validate(
            {"source": "a", "standard": "b", "item": "x", "url": "https://a.example/"}
        )
    with pytest.raises(ValidationError, match="item"):
        GroundingItem.model_validate({"source": "a", "url": "https://a.example/"})


def test_grounding_publishers() -> None:
    ref = GroundingItem.model_validate({"ref": "Docs", "url": "https://www.docs.example/page"})
    assert ref.publisher == "ref:docs.example"
    assert not ref.anchored


def test_http_links_rejected() -> None:
    with pytest.raises(ValidationError):
        ENTRY_ADAPTER.validate_python({**BASE, "links": {"homepage": "http://insecure.example/"}})


def test_split_frontmatter_handles_crlf() -> None:
    fm, body, line = split_frontmatter("---\r\nid: a\r\nkind: b\r\n---\r\n\r\n## Definition\r\n")
    assert fm == "id: a\nkind: b"
    assert body.startswith("\n## Definition")
    assert line == 5


def test_split_frontmatter_requires_header() -> None:
    with pytest.raises(ValueError, match="frontmatter"):
        split_frontmatter("## No frontmatter\n")


def test_sections_ignore_headings_in_code() -> None:
    body = "\n## One\ntext\n```\n## not a heading\n```\n## Two\nmore\n"
    sections = split_sections(body, body_line=10)
    assert [(s.name, s.line) for s in sections] == [("One", 11), ("Two", 16)]
    assert "not a heading" in sections[0].text


def test_wikilinks_with_label_and_anchor() -> None:
    links = find_wikilinks("See [[cachey|the cache]] and [[outbox#Definition]].\n[[a]]", 7)
    assert links == (("cachey", 7), ("outbox", 7), ("a", 8))


def test_load_skips_generated_index_files(mini_kb: Path) -> None:
    (mini_kb / "components" / "_index.md").write_text("# generated\n", encoding="utf-8")
    result = load_kb(mini_kb)
    assert result.issues == []
    assert sorted(d.entry.id for d in result.documents) == [
        "cache-aside",
        "cachey",
        "idempotency",
        "reconcile",
        "storey",
    ]


def test_load_reports_schema_errors(mini_kb: Path) -> None:
    (mini_kb / "components" / "data" / "kv" / "bad.md").write_text(
        "---\nid: bad\nkind: component\n---\n", encoding="utf-8"
    )
    result = load_kb(mini_kb)
    assert {i.rule for i in result.issues} == {"schema"}
    assert all(i.path == "components/data/kv/bad.md" for i in result.issues)
