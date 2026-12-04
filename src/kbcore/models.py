"""Pydantic models for KB entries and their frontmatter (docs/02-knowledge-model.md)."""

from __future__ import annotations

import datetime as dt
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator, model_validator

SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
CATEGORY_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)*$"
HTTPS_PATTERN = r"^https://\S+$"

Slug = Annotated[str, Field(pattern=SLUG_PATTERN)]
HttpsUrl = Annotated[str, Field(pattern=HTTPS_PATTERN)]


class Kind(StrEnum):
    COMPONENT = "component"
    CONCEPT = "concept"


class Level(StrEnum):
    STUB = "stub"
    CARD = "card"
    CURATED = "curated"


class ConceptType(StrEnum):
    PRINCIPLE = "principle"
    PATTERN = "pattern"
    TECHNIQUE = "technique"
    ARCHITECTURE_STYLE = "architecture-style"
    FRAMEWORK = "framework"
    QUALITY_ATTRIBUTE = "quality-attribute"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class Source(_Model):
    url: HttpsUrl
    retrieved: dt.date


class Status(_Model):
    """Changeable release facts; `as_of` is when they were last checked."""

    latest_version: str
    latest_lts: str | None = None
    released: dt.date | None = None
    as_of: dt.date

    @field_validator("latest_version", "latest_lts", mode="before")
    @classmethod
    def _numbers_to_str(cls, value: object) -> object:
        # YAML turns unquoted versions such as 19.0 into floats.
        return str(value) if isinstance(value, int | float) else value


class Related(_Model):
    requires: list[Slug] = Field(default_factory=list)
    often_with: list[Slug] = Field(default_factory=list, alias="often-with")
    contrasts: list[Slug] = Field(default_factory=list)

    def edges(self) -> list[tuple[str, str]]:
        """(relation, target) pairs, relation names as written in frontmatter."""
        return (
            [("requires", t) for t in self.requires]
            + [("often-with", t) for t in self.often_with]
            + [("contrasts", t) for t in self.contrasts]
        )


class GroundingItem(_Model):
    """Where a concept appears in established literature (docs/02 §2.9)."""

    source: str | None = None
    standard: str | None = None
    ref: str | None = None
    item: str | None = None
    url: HttpsUrl

    @model_validator(mode="after")
    def _exactly_one_kind(self) -> GroundingItem:
        kinds = [k for k in (self.source, self.standard, self.ref) if k]
        if len(kinds) != 1:
            raise ValueError("grounding needs exactly one of: source, standard, ref")
        if self.source and not self.item:
            raise ValueError("a catalog `source` grounding needs the catalog `item` name")
        return self

    @property
    def anchored(self) -> bool:
        """Catalog items and standards anchor a concept; plain refs don't."""
        return bool(self.source or self.standard)

    @property
    def publisher(self) -> str:
        if self.source:
            return f"source:{self.source}"
        if self.standard:
            return f"standard:{self.standard}"
        host = self.url.split("/")[2]
        return f"ref:{host.removeprefix('www.')}"


class _EntryBase(_Model):
    id: Slug
    level: Level
    reviewed: bool
    category: Annotated[str, Field(pattern=CATEGORY_PATTERN)]
    abstract: Annotated[str, Field(min_length=10, max_length=300)]
    aliases: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    links: dict[str, HttpsUrl] = Field(default_factory=dict)
    sources: list[Source] = Field(default_factory=list)


FacetValue = str | list[str]


class Component(_EntryBase):
    kind: Literal["component"]
    facets: dict[str, FacetValue] = Field(default_factory=dict)
    status: Status | None = None
    alternatives: list[Slug] = Field(default_factory=list)


class Concept(_EntryBase):
    kind: Literal["concept"]
    concept_type: ConceptType
    related: Related = Field(default_factory=Related)
    grounding: list[GroundingItem] = Field(default_factory=list)
    grounded: bool = True


Entry = Annotated[Component | Concept, Field(discriminator="kind")]
ENTRY_ADAPTER: TypeAdapter[Component | Concept] = TypeAdapter(Entry)
