"""KB validation rules (docs/02 §2.8, §2.9). Each rule returns issues; none of them mutate input."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from kbcore.issues import Issue, Severity
from kbcore.loader import Document
from kbcore.models import Component, Concept, Kind, Level
from kbcore.vocab import Vocab

SECTIONS: dict[tuple[Kind, Level], list[str]] = {
    (Kind.COMPONENT, Level.STUB): ["What it is"],
    (Kind.COMPONENT, Level.CARD): [
        "What it is",
        "Best fit / niches",
        "Avoid when",
        "Strengths",
        "Weaknesses",
        "Operational gotchas",
        "Scale & cost model",
        "Alternatives",
    ],
    (Kind.CONCEPT, Level.STUB): ["Definition"],
    (Kind.CONCEPT, Level.CARD): [
        "Definition",
        "Problem it solves",
        "Trade-offs",
        "Pitfalls & misconceptions",
        "Where it shows up",
        "Learn more",
    ],
}
SECTIONS[(Kind.COMPONENT, Level.CURATED)] = [*SECTIONS[(Kind.COMPONENT, Level.CARD)], "Field notes"]
SECTIONS[(Kind.CONCEPT, Level.CURATED)] = [*SECTIONS[(Kind.CONCEPT, Level.CARD)], "Field notes"]

# (min, max) body words per kind and level; curated cards may be longer because of field notes.
WORD_BUDGET: dict[tuple[Kind, Level], tuple[int, int]] = {
    (Kind.COMPONENT, Level.STUB): (0, 250),
    (Kind.COMPONENT, Level.CARD): (400, 700),
    (Kind.COMPONENT, Level.CURATED): (400, 1000),
    (Kind.CONCEPT, Level.STUB): (0, 250),
    (Kind.CONCEPT, Level.CARD): (300, 500),
    (Kind.CONCEPT, Level.CURATED): (300, 800),
}
REQUIRED_CARD_FACETS = ("delivery_model", "license", "license_class", "maintenance")
WORD = re.compile(r"\b\w[\w'.-]*\b")


@dataclass
class Context:
    docs: list[Document]
    vocab: Vocab
    by_id: dict[str, Document] = field(default_factory=dict)
    concept_terms: dict[str, str] = field(default_factory=dict)  # lowercased id/alias -> concept id

    def __post_init__(self) -> None:
        for d in self.docs:
            self.by_id.setdefault(d.entry.id, d)
            if isinstance(d.entry, Concept):
                for term in (d.entry.id, *d.entry.aliases):
                    self.concept_terms.setdefault(term.lower(), d.entry.id)


def _kind(doc: Document) -> Kind:
    return Kind(doc.entry.kind)


def word_count(doc: Document) -> int:
    text = "\n".join(s.text for s in doc.sections) if doc.sections else doc.body
    return len(WORD.findall(text))


def check_identity(ctx: Context) -> list[Issue]:
    issues = []
    seen: dict[str, str] = {}
    for d in ctx.docs:
        e = d.entry
        if e.id in seen:
            issues.append(
                Issue(d.rel_path, 1, "id.duplicate", f"id '{e.id}' also used by {seen[e.id]}")
            )
        seen.setdefault(e.id, d.rel_path)
        if d.path.stem != e.id:
            issues.append(Issue(d.rel_path, 1, "id.filename", f"file name must be '{e.id}.md'"))
        expected = f"{_kind(d)}s/{e.category}/{e.id}.md"
        if d.rel_path != expected:
            issues.append(Issue(d.rel_path, 1, "category.folder", f"expected location {expected}"))
        if not ctx.vocab.has_category(_kind(d), e.category):
            issues.append(
                Issue(
                    d.rel_path, 1, "category.unknown", f"unknown {e.kind} category '{e.category}'"
                )
            )
    return issues


def check_aliases(ctx: Context) -> list[Issue]:
    issues = []
    owner: dict[str, str] = {d.entry.id.lower(): d.entry.id for d in ctx.docs}
    for d in ctx.docs:
        for alias in d.entry.aliases:
            key = alias.lower()
            other = owner.get(key)
            if other and other != d.entry.id:
                issues.append(
                    Issue(
                        d.rel_path,
                        1,
                        "alias.duplicate",
                        f"alias '{alias}' already belongs to '{other}'",
                    )
                )
            owner.setdefault(key, d.entry.id)
    return issues


def check_references(ctx: Context) -> list[Issue]:
    issues = []
    for d in ctx.docs:
        e = d.entry
        for tag in e.tags:
            if tag.lower() not in ctx.concept_terms:
                issues.append(
                    Issue(
                        d.rel_path, 1, "tag.unresolved", f"tag '{tag}' is not a concept id or alias"
                    )
                )
        if isinstance(e, Concept):
            for relation, target in e.related.edges():
                t = ctx.by_id.get(target)
                if not t or not isinstance(t.entry, Concept):
                    issues.append(
                        Issue(
                            d.rel_path,
                            1,
                            "related.unresolved",
                            f"related.{relation} '{target}' is not a concept",
                        )
                    )
        if isinstance(e, Component):
            for alt in e.alternatives:
                t = ctx.by_id.get(alt)
                if alt == e.id or not t or not isinstance(t.entry, Component):
                    issues.append(
                        Issue(
                            d.rel_path,
                            1,
                            "alternative.unresolved",
                            f"alternative '{alt}' is not another component",
                        )
                    )
        for target, line in d.wikilinks:
            if target not in ctx.by_id:
                issues.append(
                    Issue(
                        d.rel_path,
                        line,
                        "wikilink.unresolved",
                        f"[[{target}]] has no matching entry",
                    )
                )
    return issues


def check_facets(ctx: Context) -> list[Issue]:
    issues = []
    for d in ctx.docs:
        e = d.entry
        if not isinstance(e, Component):
            continue
        allowed = ctx.vocab.facets_for(e.category)
        for name, value in e.facets.items():
            spec = allowed.get(name)
            if spec is None:
                issues.append(
                    Issue(
                        d.rel_path,
                        1,
                        "facet.unknown",
                        f"facet '{name}' is not defined for {e.category}",
                    )
                )
                continue
            if spec.multi != isinstance(value, list):
                shape = "a list" if spec.multi else "a single value"
                issues.append(
                    Issue(d.rel_path, 1, "facet.shape", f"facet '{name}' must be {shape}")
                )
            for v in value if isinstance(value, list) else [value]:
                if v not in spec.values:
                    issues.append(
                        Issue(d.rel_path, 1, "facet.value", f"{name}='{v}' is not in the vocab")
                    )
        if e.level != Level.STUB:
            for name in REQUIRED_CARD_FACETS:
                if name not in e.facets:
                    issues.append(
                        Issue(d.rel_path, 1, "facet.required", f"cards need facet '{name}'")
                    )
    return issues


def check_card_metadata(ctx: Context) -> list[Issue]:
    issues = []
    for d in ctx.docs:
        e = d.entry
        if isinstance(e, Component) and "homepage" not in e.links:
            issues.append(
                Issue(
                    d.rel_path,
                    1,
                    "links.homepage",
                    "components need links.homepage (pinned identity)",
                )
            )
        if e.level == Level.STUB:
            continue
        if not e.sources:
            issues.append(Issue(d.rel_path, 1, "sources.missing", "cards need at least one source"))
        if isinstance(e, Component) and e.status is None:
            issues.append(
                Issue(d.rel_path, 1, "status.missing", "component cards need status with as_of")
            )
    return issues


def check_structure(ctx: Context) -> list[Issue]:
    issues = []
    for d in ctx.docs:
        key = (_kind(d), d.entry.level)
        want = SECTIONS[key]
        got = [s.name for s in d.sections]
        if got != want:
            issues.append(
                Issue(d.rel_path, d.body_line, "sections", f"sections {got} must be exactly {want}")
            )
        lo, hi = WORD_BUDGET[key]
        words = word_count(d)
        if not lo <= words <= hi:
            issues.append(
                Issue(
                    d.rel_path,
                    d.body_line,
                    "words",
                    f"{words} words; budget for {key[1]} is {lo}-{hi}",
                )
            )
    return issues


def check_grounding(ctx: Context) -> list[Issue]:
    issues = []
    sources = ctx.vocab.concept_sources
    for d in ctx.docs:
        e = d.entry
        if not isinstance(e, Concept):
            continue
        for g in e.grounding:
            if g.source and (g.source not in sources or sources[g.source].usage == "discovery"):
                issues.append(
                    Issue(
                        d.rel_path,
                        1,
                        "grounding.source",
                        f"'{g.source}' is not a grounding catalog",
                    )
                )
        if not e.grounded:
            if not e.reviewed:
                msg = "grounded: false needs maintainer approval (reviewed: true)"
                issues.append(Issue(d.rel_path, 1, "grounding.approval", msg, Severity.WARNING))
            continue
        if not any(g.anchored for g in e.grounding):
            issues.append(
                Issue(
                    d.rel_path,
                    1,
                    "grounding.missing",
                    "needs a catalog source or standard (or grounded: false)",
                )
            )
        elif e.level != Level.STUB and len({g.publisher for g in e.grounding}) < 2:
            issues.append(
                Issue(
                    d.rel_path,
                    1,
                    "grounding.card",
                    "cards need grounding from at least 2 publishers",
                )
            )
    return issues


RULES: list[Callable[[Context], list[Issue]]] = [
    check_identity,
    check_aliases,
    check_references,
    check_facets,
    check_card_metadata,
    check_structure,
    check_grounding,
]
