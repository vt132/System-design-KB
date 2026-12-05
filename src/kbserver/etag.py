"""ETag = index build id for GET responses (docs/03 §3.5): content only changes with a new build,
so a client holding the current build id gets 304 Not Modified."""

from __future__ import annotations

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CACHED_PREFIXES = ("/api/", "/raw/", "/llms.txt")


class ETagMiddleware:
    def __init__(self, app: ASGIApp, build_id: str) -> None:
        self.app = app
        self.etag = f'"{build_id}"'

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] not in ("GET", "HEAD")
            or not scope["path"].startswith(CACHED_PREFIXES)
        ):
            await self.app(scope, receive, send)
            return
        match = Headers(scope=scope).get("if-none-match", "")
        if self.etag in [t.strip() for t in match.split(",")] or match.strip() == "*":
            headers = [(b"etag", self.etag.encode()), (b"cache-control", b"no-cache")]
            await send({"type": "http.response.start", "status": 304, "headers": headers})
            await send({"type": "http.response.body", "body": b""})
            return

        async def with_etag(message: Message) -> None:
            if message["type"] == "http.response.start" and message["status"] == 200:
                headers = MutableHeaders(scope=message)
                headers["etag"] = self.etag
                headers["cache-control"] = "no-cache"
            await send(message)

        await self.app(scope, receive, with_etag)
