"""REST + OpenAPI over the same service as the MCP tools (docs/03 §3.5): `POST /api/v1/<tool>`
with the tool's arguments as a JSON body, plus GET shortcuts for browsing and fetching."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from kbcore.query import (
    CompareResult,
    EntryResult,
    MatchResult,
    RelatedResult,
    SearchResult,
    TagResult,
    TreeResult,
)
from kbserver.framing import Framed
from kbserver.service import KbService

FacetArg = dict[str, str | list[str]]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TreeBody(_Body):
    path: str = ""
    depth: int = Field(1, ge=1, le=5)


class TagBody(_Body):
    term: str


class SearchBody(_Body):
    query: str = ""
    kind: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    facets: FacetArg | None = None
    limit: int = Field(10, ge=1, le=50)


class GetBody(_Body):
    id: str
    sections: list[str] | None = None


class CompareBody(_Body):
    ids: list[str] = Field(min_length=1, max_length=10)
    facets: list[str] | None = None


class MatchBody(_Body):
    category: str
    must: FacetArg | None = None
    prefer: FacetArg | None = None
    limit: int = Field(10, ge=1, le=50)


class RelatedBody(_Body):
    id: str
    relation: str | None = None


def _svc(request: Request) -> KbService:
    service: KbService = request.app.state.service
    return service


router = APIRouter(prefix="/api/v1", tags=["kb"])


@router.post("/tree")
def tree(body: TreeBody, request: Request) -> Framed[TreeResult]:
    """Browse the category tree (MCP: kb_tree)."""
    return _svc(request).tree(body.path, body.depth)


@router.post("/tag")
def tag(body: TagBody, request: Request) -> Framed[TagResult]:
    """Resolve a keyword or alias to an entry (MCP: kb_tag)."""
    return _svc(request).tag(body.term)


@router.post("/search")
def search(body: SearchBody, request: Request) -> Framed[SearchResult]:
    """Full-text search with hard filters (MCP: kb_search)."""
    b = body
    return _svc(request).search(b.query, b.kind, b.category, b.tags, b.facets, b.limit)


@router.post("/get")
def get(body: GetBody, request: Request) -> Framed[EntryResult]:
    """Fetch an entry or some of its sections (MCP: kb_get)."""
    return _svc(request).get(body.id, body.sections)


@router.post("/compare")
def compare(body: CompareBody, request: Request) -> Framed[CompareResult]:
    """Facet table for several entries (MCP: kb_compare)."""
    return _svc(request).compare(body.ids, body.facets)


@router.post("/match")
def match(body: MatchBody, request: Request) -> Framed[MatchResult]:
    """Rank a category's components against facet constraints (MCP: kb_match)."""
    return _svc(request).match(body.category, body.must, body.prefer, body.limit)


@router.post("/related")
def related(body: RelatedBody, request: Request) -> Framed[RelatedResult]:
    """Graph neighbours of an entry (MCP: kb_related)."""
    return _svc(request).related(body.id, body.relation)


@router.get("/tree")
def tree_get(
    request: Request, path: str = "", depth: Annotated[int, Query(ge=1, le=5)] = 1
) -> Framed[TreeResult]:
    """Browse the category tree (GET form, cacheable by ETag)."""
    return _svc(request).tree(path, depth)


@router.get("/entries/{entry_id}")
def entry_get(
    entry_id: str, request: Request, sections: Annotated[list[str] | None, Query()] = None
) -> Framed[EntryResult]:
    """Fetch an entry (GET form, cacheable by ETag); repeat `sections` to pick several."""
    return _svc(request).get(entry_id, sections)
