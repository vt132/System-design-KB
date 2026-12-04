"""HTTP application factory.

Walking skeleton for the local Docker deployment: health and version only.
M4 adds /mcp (stateless Streamable HTTP), /api/v1 (REST), /raw and /llms.txt (docs/03, docs/10).
"""

import os

from fastapi import FastAPI

from kbcore import __version__


def create_app() -> FastAPI:
    """Build the app. Read-only: it never writes to disk and makes no LLM calls."""
    app = FastAPI(title="System Design KB", version=__version__)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        """Liveness check used by Docker and the container host."""
        return {"status": "ok"}

    @app.get("/version")
    def version() -> dict[str, str]:
        """Package version and the build id of the baked-in index (`dev` outside an image)."""
        return {"version": __version__, "build_id": os.environ.get("KB_BUILD_ID", "dev")}

    return app
