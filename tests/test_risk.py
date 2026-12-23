"""Risk classes (docs/08 §8.3 L6): who has to agree before a change merges."""

import pytest

from kbingest.checks.risk import Change, Risk, classify, classify_all

PATH = "kb/components/data/kv/memq.md"
STUB = """---
id: memq
kind: component
level: stub
reviewed: false
category: data/kv
abstract: An in-memory key-value store used as a cache.
facets:
  license: [MIT]
  maintenance: active
links:
  homepage: https://memq.example/start
---

## What it is

MemQ keeps values in memory.
"""
CONCEPT = """---
id: outbox
kind: concept
concept_type: pattern
level: stub
reviewed: false
category: messaging
abstract: Store an event together with the change it describes.
---

## Definition

Text.
"""


def risk_of(old: str, new: str) -> Risk:
    assert old in STUB
    return classify(Change(PATH, STUB, STUB.replace(old, new))).risk


def test_new_files() -> None:
    assert classify(Change(PATH, None, STUB)).risk == Risk.AUTO, "a new stub"
    claims = STUB.replace("reviewed: false", "reviewed: true")
    assert classify(Change(PATH, None, claims)).risk == Risk.REVIEW, "a worker can't approve itself"
    card = STUB.replace("level: stub", "level: card")
    assert classify(Change(PATH, None, card)).risk == Risk.REVIEW
    concept = Change("kb/concepts/messaging/outbox.md", None, CONCEPT)
    assert classify(concept).risk == Risk.ALWAYS_REVIEW


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("keeps values in memory", "stores values in memory", Risk.AUTO),
        ("used as a cache", "used as a fast cache", Risk.AUTO),
        ("maintenance: active", "maintenance: archived", Risk.REVIEW),
        ("https://memq.example/start", "https://memq.example/docs", Risk.REVIEW),
        ("level: stub", "level: card", Risk.REVIEW),
        ("links:", "alternatives: [redis]\nlinks:", Risk.REVIEW),
        ("reviewed: false", "reviewed: true", Risk.REVIEW),
        ("https://memq.example/start", "https://memq.example.evil/start", Risk.ALWAYS_REVIEW),
        ("links:\n", "links:\n  docs: https://other.example\n", Risk.ALWAYS_REVIEW),
        ("[MIT]", "[Apache-2.0]", Risk.ALWAYS_REVIEW),
        ("category: data/kv", "category: data/sql", Risk.ALWAYS_REVIEW),
        ("level: stub", "level: stub\naliases: [redis]", Risk.ALWAYS_REVIEW),
        ("kind: component", "kind: nonsense", Risk.ALWAYS_REVIEW),
    ],
)
def test_updates(old: str, new: str, expected: Risk) -> None:
    assert risk_of(old, new) == expected


def test_a_reviewed_entry_never_changes_silently() -> None:
    reviewed = STUB.replace("reviewed: false", "reviewed: true")
    edited = reviewed.replace("keeps values", "loses values")
    assert classify(Change(PATH, reviewed, edited)).risk == Risk.REVIEW
    demoted = edited.replace("reviewed: true", "reviewed: false")
    assert classify(Change(PATH, reviewed, demoted)).risk == Risk.REVIEW


@pytest.mark.parametrize(
    "path",
    ["kb/vocab/taxonomy.yaml", "scope.md", ".github/workflows/ci.yml", "kb/components/../../x.md"],
)
def test_files_that_are_not_entries_always_need_a_person(path: str) -> None:
    assert classify(Change(path, None, STUB)).risk == Risk.ALWAYS_REVIEW


def test_an_entry_must_be_where_its_id_and_category_say() -> None:
    elsewhere = Change("kb/components/data/kv/redis.md", None, STUB)
    assert classify(elsewhere).risk == Risk.ALWAYS_REVIEW


def test_a_batch_is_as_risky_as_its_riskiest_change() -> None:
    new = Change(PATH, None, STUB)
    deleted = Change("kb/components/data/kv/old.md", STUB, None)
    assert classify_all([new, new]).risk == Risk.AUTO
    batch = classify_all([new, deleted, new])
    assert batch.risk == Risk.ALWAYS_REVIEW
    assert batch.reasons == ["kb/components/data/kv/old.md: deletes or moves an entry"]
