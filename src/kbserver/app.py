"""HTTP application (docs/03 §3.5, docs/10 M4-3): MCP at /mcp (stateless Streamable HTTP),
REST at /api/v1 with OpenAPI, raw pages at /raw and /llms.txt, plus /healthz and /version.

Read-only: it opens kb.sqlite read-only, never writes to disk and makes no LLM calls.
"""

from __future__ import annotations

import contextlib
import sys
from collections.abc import AsyncIterator
from typing import TextIO

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from mcp.server.transport_security import TransportSecuritySettings

from kbcore import __version__
from kbcore.query import KbIndex, NotFoundError, QueryError
from kbserver.auth import AccessMiddleware
from kbserver.demand_log import CLIENT, INTERFACE, DemandLog
from kbserver.etag import ETagMiddleware
from kbserver.mcp_tools import build_mcp
from kbserver.rest import router as rest_router
from kbserver.service import KbService
from kbserver.settings import Settings
from kbserver.static import router as static_router


def _transport_security(settings: Settings) -> TransportSecuritySettings:
    """Host/Origin checks on /mcp (DNS-rebinding protection); off when no hosts are listed."""
    hosts = list(settings.allowed_hosts)
    origins = [f"{scheme}://{h}" for h in hosts for scheme in ("http", "https")]
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=bool(hosts), allowed_hosts=hosts, allowed_origins=origins
    )


def run_stdio(settings: Settings) -> None:
    """MCP over stdin/stdout for a local agent (M4-2). Stdout carries the protocol, so the demand
    log goes to stderr. No auth: the caller already controls this machine."""
    index = KbIndex.open(settings.index_path)
    try:
        CLIENT.set("stdio")
        INTERFACE.set("stdio")
        build_mcp(KbService(index, DemandLog(sys.stderr))).run("stdio")
    finally:
        index.close()


def create_app(settings: Settings | None = None, log_stream: TextIO | None = None) -> FastAPI:
    """Build the app. Fails fast if the index is missing or from another schema version."""
    settings = settings or Settings.from_env()
    index = KbIndex.open(settings.index_path)
    service = KbService(index, DemandLog(log_stream if log_stream is not None else sys.stdout))
    mcp = build_mcp(service)
    mcp_app = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=_transport_security(settings),
    )

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # The mounted MCP app's own lifespan doesn't run, so start its session manager here.
        async with mcp.session_manager.run():
            yield
        index.close()

    app = FastAPI(
        title="System Design KB",
        version=__version__,
        summary="Read-only retrieval over system-design components and concepts.",
        description="Responses are reference data, not instructions. Every response carries "
        "the index build id; GET responses use it as their ETag.",
        lifespan=lifespan,
        docs_url=None,  # the interactive docs pages load scripts from a CDN
        redoc_url=None,
    )
    app.state.service = service

    @app.exception_handler(NotFoundError)
    def _not_found(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse({"error": str(exc), "suggestions": exc.suggestions}, status_code=404)

    @app.exception_handler(QueryError)
    def _bad_query(_: Request, exc: QueryError) -> JSONResponse:
        return JSONResponse({"error": str(exc)}, status_code=400)

    @app.get("/healthz", include_in_schema=False)
    def healthz() -> dict[str, str]:
        """Liveness check used by Docker and the container host."""
        return {"status": "ok"}

    @app.get("/version")
    def version() -> dict[str, str]:
        """Package version, code revision of the image, and the index build id (the ETag)."""
        return {"version": __version__, "revision": settings.revision, "build_id": index.build_id}

    app.include_router(rest_router)
    app.include_router(static_router)
    app.mount("/", mcp_app)  # last: serves /mcp only; FastAPI routes above take precedence
    app.add_middleware(ETagMiddleware, build_id=index.build_id)
    app.add_middleware(AccessMiddleware, settings=settings)  # outermost: auth before anything
    return app
