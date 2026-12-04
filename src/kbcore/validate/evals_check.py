"""Check that golden queries (evals/queries.yaml, docs/09) use real entries and valid filters."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kbcore.issues import Issue
from kbcore.models import FacetValue, Kind
from kbcore.validate.rules import Context


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Filters(_Model):
    category: str
    facets: dict[str, FacetValue] = Field(default_factory=dict)


class GoldenQuery(_Model):
    id: str
    type: Literal["keyword", "alias", "constraint", "scenario"]
    split: Literal["dev", "holdout"]
    query: str
    expect_any_of: list[str]
    expect_none_of: list[str] = Field(default_factory=list)
    filters: Filters | None = None


class QueriesFile(_Model):
    version: int
    queries: list[GoldenQuery]


def load_queries(path: Path) -> QueriesFile:
    return QueriesFile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def check_evals(path: Path, ctx: Context) -> list[Issue]:
    rel = path.as_posix()
    try:
        qf = load_queries(path)
    except (ValidationError, yaml.YAMLError) as exc:
        return [Issue(rel, 1, "evals.schema", str(exc).splitlines()[0])]
    issues = []
    seen: set[str] = set()
    for q in qf.queries:
        if q.id in seen:
            issues.append(Issue(rel, 1, "evals.duplicate", f"duplicate query id {q.id}"))
        seen.add(q.id)
        for target in q.expect_any_of + q.expect_none_of:
            if target not in ctx.by_id:
                issues.append(
                    Issue(rel, 1, "evals.unknown-id", f"{q.id}: unknown entry '{target}'")
                )
        if q.filters:
            if not ctx.vocab.has_category(Kind.COMPONENT, q.filters.category):
                issues.append(
                    Issue(rel, 1, "evals.filter", f"{q.id}: unknown category {q.filters.category}")
                )
                continue
            allowed = ctx.vocab.facets_for(q.filters.category)
            for name, value in q.filters.facets.items():
                spec = allowed.get(name)
                for v in value if isinstance(value, list) else [value]:
                    if spec is None or v not in spec.values:
                        issues.append(
                            Issue(rel, 1, "evals.filter", f"{q.id}: invalid filter {name}={v}")
                        )
    return issues
