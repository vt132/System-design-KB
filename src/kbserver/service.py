"""The one path from MCP, REST and static routes to `kbcore.query`: frames results and writes
the demand log. Adapters stay thin and behave the same."""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypeVar

from pydantic import BaseModel

from kbcore.models import FacetValue
from kbcore.query import (
    CompareResult,
    EntryResult,
    KbIndex,
    MatchResult,
    NotFoundError,
    QueryError,
    RelatedResult,
    SearchResult,
    TagResult,
    TreeResult,
)
from kbserver.demand_log import DemandLog
from kbserver.framing import Framed

T = TypeVar("T")
R = TypeVar("R", bound=BaseModel)


def entry_ids(node: object) -> list[str]:
    """Ids of every entry summary in a dumped result, in order, without repeats."""
    found: list[str] = []

    def walk(n: object) -> None:
        if isinstance(n, dict):
            if {"id", "kind", "abstract"} <= n.keys():
                found.append(str(n["id"]))
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)

    walk(node)
    return list(dict.fromkeys(found))


class KbService:
    def __init__(self, index: KbIndex, log: DemandLog) -> None:
        self.index = index
        self._log = log

    @property
    def build_id(self) -> str:
        return self.index.build_id

    def _run(self, tool: str, args: dict[str, Any], call: Callable[[], T]) -> T:
        start = time.perf_counter()
        status, ids = "ok", []
        try:
            result = call()
        except NotFoundError:
            status = "not_found"
            raise
        except QueryError:
            status = "invalid"
            raise
        except Exception:
            status = "error"
            raise
        else:
            if isinstance(result, BaseModel):
                ids = entry_ids(result.model_dump(mode="json"))
            return result
        finally:
            ms = (time.perf_counter() - start) * 1000
            self._log.record(
                tool=tool, args=args, status=status, ids=ids, build_id=self.build_id, ms=ms
            )

    def _framed(
        self, cls: type[Framed[R]], tool: str, args: dict[str, Any], call: Callable[[], R]
    ) -> Framed[R]:
        # `cls` is the concrete Framed[...] so `result` serializes with all of its fields.
        return cls(result=self._run(tool, args, call))

    def tree(self, path: str = "", depth: int = 1) -> Framed[TreeResult]:
        args = {"path": path, "depth": depth}
        return self._framed(
            Framed[TreeResult], "kb_tree", args, lambda: self.index.tree(path, depth)
        )

    def tag(self, term: str) -> Framed[TagResult]:
        return self._framed(
            Framed[TagResult], "kb_tag", {"term": term}, lambda: self.index.tag(term)
        )

    def search(
        self,
        query: str = "",
        kind: str | None = None,
        category: str | None = None,
        tags: Sequence[str] | None = None,
        facets: Mapping[str, FacetValue] | None = None,
        limit: int = 10,
    ) -> Framed[SearchResult]:
        args = {
            "query": query,
            "kind": kind,
            "category": category,
            "tags": list(tags) if tags else None,
            "facets": dict(facets) if facets else None,
            "limit": limit,
        }
        return self._framed(
            Framed[SearchResult],
            "kb_search",
            args,
            lambda: self.index.search(
                query, kind=kind, category=category, tags=tags, facets=facets, limit=limit
            ),
        )

    def get(self, entry_id: str, sections: Sequence[str] | None = None) -> Framed[EntryResult]:
        args = {"id": entry_id, "sections": list(sections) if sections is not None else None}
        return self._framed(
            Framed[EntryResult], "kb_get", args, lambda: self.index.get(entry_id, sections)
        )

    def compare(
        self, ids: Sequence[str], facets: Sequence[str] | None = None
    ) -> Framed[CompareResult]:
        args = {"ids": list(ids), "facets": list(facets) if facets is not None else None}
        return self._framed(
            Framed[CompareResult], "kb_compare", args, lambda: self.index.compare(ids, facets)
        )

    def match(
        self,
        category: str,
        must: Mapping[str, FacetValue] | None = None,
        prefer: Mapping[str, FacetValue] | None = None,
        limit: int = 10,
    ) -> Framed[MatchResult]:
        args = {"category": category, "must": must, "prefer": prefer, "limit": limit}
        return self._framed(
            Framed[MatchResult],
            "kb_match",
            args,
            lambda: self.index.match(category, must, prefer, limit),
        )

    def related(self, entry_id: str, relation: str | None = None) -> Framed[RelatedResult]:
        args = {"id": entry_id, "relation": relation}
        return self._framed(
            Framed[RelatedResult],
            "kb_related",
            args,
            lambda: self.index.related(entry_id, relation),
        )

    def page(self, path: str) -> str:
        """Raw page text (entry file, `_index.md`, `llms.txt`); logged as tool `page`."""
        return self._run("page", {"path": path}, lambda: self.index.page(path))
