"""Anonymous demand log: one JSON line per query (docs/03 §3.6, D29, 08 L7).

Lines go to stdout for HTTP (the host collects them) and to stderr for stdio, where stdout is the
MCP protocol channel. No IP addresses or key material are logged; `client` is the API key id,
"anonymous" when auth is off, or "stdio".
"""

from __future__ import annotations

import datetime as dt
import json
from contextvars import ContextVar
from typing import Any, TextIO

CLIENT: ContextVar[str] = ContextVar("kb_client", default="anonymous")
INTERFACE: ContextVar[str] = ContextVar("kb_interface", default="mcp")

MAX_STRING = 200
MAX_ITEMS = 20


def _clip(value: Any) -> Any:
    """Keep logged arguments small: long strings and lists are cut."""
    if isinstance(value, str):
        return value[:MAX_STRING]
    if isinstance(value, list | tuple):
        return [_clip(v) for v in value[:MAX_ITEMS]]
    if isinstance(value, dict):
        return {str(k)[:MAX_STRING]: _clip(v) for k, v in list(value.items())[:MAX_ITEMS]}
    return value


class DemandLog:
    def __init__(self, stream: TextIO | None) -> None:
        self._stream = stream

    def record(
        self,
        *,
        tool: str,
        args: dict[str, Any],
        status: str,
        ids: list[str],
        build_id: str,
        ms: float,
    ) -> None:
        if self._stream is None:
            return
        line = {
            "ts": dt.datetime.now(dt.UTC).isoformat(timespec="milliseconds"),
            "event": "kb_query",
            "interface": INTERFACE.get(),
            "client": CLIENT.get(),
            "tool": tool,
            "args": _clip({k: v for k, v in args.items() if v is not None}),
            "status": status,
            "result_count": len(ids),
            "ids": ids[:MAX_ITEMS],
            "build_id": build_id,
            "ms": round(ms, 2),
        }
        self._stream.write(json.dumps(line, sort_keys=True, ensure_ascii=False) + "\n")
        self._stream.flush()
