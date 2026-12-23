"""L6 risk classes: who has to agree before a change to the repository merges (docs/08 §8.3 L6,
D19). Decided by code from the file before and after the change, never from what a worker or a PR
description claims. Anything the policy doesn't name as low-risk needs a person.

The caller must have run L1-L5 already: flagged changes go to quarantine and never get this far.
Contributor PRs are never auto-merged, whatever the class of their changes.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import IntEnum
from urllib.parse import urlsplit

import yaml
from pydantic import ValidationError

from kbcore.loader import split_frontmatter
from kbcore.models import ENTRY_ADAPTER, Component, Concept, Level

ENTRY_PREFIXES = ("kb/components/", "kb/concepts/")
_IDENTITY = ("id", "kind", "category", "aliases")
_LICENCE_FACETS = ("license", "license_class")
_TEXT_FIELDS = ("abstract", "sources")  # with the body: all that a low-risk update may touch


class Risk(IntEnum):
    """Ordered: a batch is as risky as its riskiest change."""

    AUTO = 0
    REVIEW = 1
    ALWAYS_REVIEW = 2

    @property
    def label(self) -> str:
        return ("auto-merge", "human review", "always human review")[self]


@dataclass(frozen=True)
class Change:
    path: str  # from the repository root, forward slashes
    before: str | None  # None: a new file
    after: str | None  # None: deleted


@dataclass(frozen=True)
class Verdict:
    risk: Risk
    reasons: list[str]


def classify(change: Change) -> Verdict:
    if not change.path.startswith(ENTRY_PREFIXES):
        return Verdict(Risk.ALWAYS_REVIEW, ["not a KB entry (vocabulary, scope, code, docs, ...)"])
    if change.after is None:
        return Verdict(Risk.ALWAYS_REVIEW, ["deletes or moves an entry"])
    new = _entry(change.after)
    if new is None:
        return Verdict(Risk.ALWAYS_REVIEW, ["not a readable entry"])
    if change.path != f"kb/{new.kind}s/{new.category}/{new.id}.md":
        return Verdict(Risk.ALWAYS_REVIEW, ["the file is not where its id and category say"])
    if change.before is None:
        return _new_entry(new)
    old = _entry(change.before)
    if old is None:
        return Verdict(Risk.ALWAYS_REVIEW, ["the current entry is not readable"])
    return _update(old, new, change)


def classify_all(changes: Iterable[Change]) -> Verdict:
    """The class of a whole batch, with the reasons that decided it."""
    verdicts = [(c.path, classify(c)) for c in changes]
    risk = max((v.risk for _, v in verdicts), default=Risk.AUTO)
    if risk == Risk.AUTO:
        return Verdict(risk, [])
    return Verdict(risk, [f"{p}: {r}" for p, v in verdicts if v.risk == risk for r in v.reasons])


def _new_entry(new: Component | Concept) -> Verdict:
    if isinstance(new, Concept):
        return Verdict(Risk.ALWAYS_REVIEW, ["new concept"])
    if new.level != Level.STUB:
        return Verdict(Risk.REVIEW, [f"new {new.level}"])
    if new.reviewed:
        return Verdict(Risk.REVIEW, ["new stub that claims to be reviewed"])
    return Verdict(Risk.AUTO, [])


def _update(old: Component | Concept, new: Component | Concept, change: Change) -> Verdict:
    a, b = old.model_dump(mode="json"), new.model_dump(mode="json")
    changed = {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}
    always = [f"changes {k}" for k in _IDENTITY if k in changed]
    if _hosts(old) != _hosts(new):
        always.append("changes a link's domain")
    facets_a, facets_b = a.get("facets") or {}, b.get("facets") or {}
    always += [f"changes facet {f}" for f in _LICENCE_FACETS if facets_a.get(f) != facets_b.get(f)]
    if always:
        return Verdict(Risk.ALWAYS_REVIEW, always)
    review = [f"changes {k}" for k in sorted(changed) if k not in _TEXT_FIELDS]
    if old.reviewed and new.reviewed and change.before != change.after:
        # A person approved the old text, not this one.
        review.append("changes an entry that stays marked as reviewed")
    return Verdict(Risk.REVIEW, review) if review else Verdict(Risk.AUTO, [])


def _hosts(entry: Component | Concept) -> dict[str, str | None]:
    return {name: urlsplit(url).hostname for name, url in entry.links.items()}


def _entry(text: str) -> Component | Concept | None:
    try:
        return ENTRY_ADAPTER.validate_python(yaml.safe_load(split_frontmatter(text)[0]))
    except (ValueError, yaml.YAMLError, ValidationError):
        return None
