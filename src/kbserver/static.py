"""Static pages from the index (docs/03 §3.5): raw entry Markdown, generated `_index.md` files
and `llms.txt`, for agents that can only fetch URLs and for people."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse

from kbserver.service import KbService

router = APIRouter(include_in_schema=False)


def _page(request: Request, path: str, media_type: str) -> PlainTextResponse:
    service: KbService = request.app.state.service
    return PlainTextResponse(service.page(path), media_type=media_type)


@router.get("/llms.txt")
def llms_txt(request: Request) -> PlainTextResponse:
    return _page(request, "llms.txt", "text/plain; charset=utf-8")


@router.get("/raw/{path:path}")
def raw(path: str, request: Request) -> PlainTextResponse:
    """`/raw/components/data/kv/redis.md`, or `/raw/components/data/` for a category index."""
    return _page(request, path, "text/markdown; charset=utf-8")
