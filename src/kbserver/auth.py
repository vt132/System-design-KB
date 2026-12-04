"""Access middleware for every route except health and version: bearer API keys (when configured),
per-client rate limit, and the client/interface context for the demand log (docs/03 §3.5)."""

from __future__ import annotations

import json

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from kbserver.demand_log import CLIENT, INTERFACE
from kbserver.keys import hash_key
from kbserver.ratelimit import RateLimiter
from kbserver.settings import Settings

PUBLIC_PATHS = frozenset({"/healthz", "/version", "/openapi.json"})


def interface_for(path: str) -> str:
    if path.startswith("/mcp"):
        return "mcp"
    if path.startswith("/api/"):
        return "rest"
    return "static"


async def _reply(send: Send, status: int, error: str, headers: dict[str, str]) -> None:
    body = json.dumps({"error": error}).encode()
    raw = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
    raw += [(k.encode(), v.encode()) for k, v in headers.items()]
    await send({"type": "http.response.start", "status": status, "headers": raw})
    await send({"type": "http.response.body", "body": body})


class AccessMiddleware:
    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.keys = settings.api_keys
        self.limiter = RateLimiter(settings.rate_limit_per_minute)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in PUBLIC_PATHS:
            await self.app(scope, receive, send)
            return
        client = "anonymous"
        bucket = "ip:" + str((scope.get("client") or ("?", 0))[0])
        if self.keys:
            scheme, _, token = Headers(scope=scope).get("authorization", "").partition(" ")
            key_id = self.keys.get(hash_key(token.strip())) if scheme.lower() == "bearer" else None
            if key_id is None:
                await _reply(
                    send, 401, "missing or invalid API key", {"www-authenticate": "Bearer"}
                )
                return
            client = bucket = key_id
        wait = self.limiter.retry_after(bucket)
        if wait:
            await _reply(send, 429, "rate limit exceeded", {"retry-after": str(wait)})
            return
        tokens = (CLIENT.set(client), INTERFACE.set(interface_for(scope["path"])))
        try:
            await self.app(scope, receive, send)
        finally:
            INTERFACE.reset(tokens[1])
            CLIENT.reset(tokens[0])
