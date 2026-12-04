"""Controlled vocabulary: taxonomy, facet vocab and anchor catalogs (kb/vocab/, docs/02)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kbcore.models import CATEGORY_PATTERN, SLUG_PATTERN, Kind

ALL_COMPONENTS = "*"


class VocabError(Exception):
    """A vocab file is missing or malformed. The message names the file."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Category(_Model):
    path: str = Field(pattern=CATEGORY_PATTERN)
    title: str
    abstract: str

    @property
    def parent(self) -> str | None:
        return self.path.rsplit("/", 1)[0] if "/" in self.path else None


class _TaxonomyFile(_Model):
    version: int
    components: list[Category]
    concepts: list[Category]


class FacetSpec(_Model):
    description: str
    multi: bool
    values: dict[str, str]


class ConceptSource(_Model):
    id: str = Field(pattern=SLUG_PATTERN)
    title: str
    url: str = Field(pattern=r"^https://")
    license: str
    usage: Literal["adaptable", "reference", "discovery"]
    harvest: Literal["auto", "manual"] = "auto"
    covers: list[str] = Field(default_factory=list)


class _ConceptSourcesFile(_Model):
    version: int
    sources: list[ConceptSource]


@dataclass(frozen=True)
class Vocab:
    categories: dict[Kind, dict[str, Category]]
    facets: dict[str, dict[str, FacetSpec]]
    concept_sources: dict[str, ConceptSource]

    def has_category(self, kind: Kind, path: str) -> bool:
        return path in self.categories[kind]

    def facets_for(self, category: str) -> dict[str, FacetSpec]:
        """Facets allowed for a component category: "*" plus every ancestor path, nearest wins."""
        allowed = dict(self.facets.get(ALL_COMPONENTS, {}))
        parts = category.split("/")
        for i in range(1, len(parts) + 1):
            allowed.update(self.facets.get("/".join(parts[:i]), {}))
        return allowed


def _read_yaml(path: Path) -> object:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise VocabError(f"{path}: file not found") from exc
    except yaml.YAMLError as exc:
        raise VocabError(f"{path}: invalid YAML: {exc}") from exc


def load_vocab(kb_root: Path) -> Vocab:
    vocab_dir = kb_root / "vocab"
    try:
        tax = _TaxonomyFile.model_validate(_read_yaml(vocab_dir / "taxonomy.yaml"))
        sources = _ConceptSourcesFile.model_validate(_read_yaml(vocab_dir / "concept-sources.yaml"))
    except ValidationError as exc:
        raise VocabError(f"{vocab_dir}: {exc}") from exc

    categories: dict[Kind, dict[str, Category]] = {Kind.COMPONENT: {}, Kind.CONCEPT: {}}
    for kind, items in ((Kind.COMPONENT, tax.components), (Kind.CONCEPT, tax.concepts)):
        for cat in items:
            if cat.path in categories[kind]:
                raise VocabError(f"taxonomy.yaml: duplicate {kind} category {cat.path}")
            if cat.parent and cat.parent not in categories[kind]:
                raise VocabError(f"taxonomy.yaml: {cat.path} listed before its parent {cat.parent}")
            categories[kind][cat.path] = cat

    facets: dict[str, dict[str, FacetSpec]] = {}
    for path in sorted((vocab_dir / "facets").glob("*.yaml")):
        raw = _read_yaml(path) or {}
        if not isinstance(raw, dict):
            raise VocabError(f"{path}: expected a mapping of category -> facets")
        for cat, specs in raw.items():
            if cat != ALL_COMPONENTS and cat not in categories[Kind.COMPONENT]:
                raise VocabError(f"{path}: facets for unknown component category {cat}")
            try:
                parsed = {name: FacetSpec.model_validate(s) for name, s in specs.items()}
            except (ValidationError, AttributeError) as exc:
                raise VocabError(f"{path}: {cat}: {exc}") from exc
            facets.setdefault(cat, {}).update(parsed)

    return Vocab(
        categories=categories,
        facets=facets,
        concept_sources={s.id: s for s in sources.sources},
    )
