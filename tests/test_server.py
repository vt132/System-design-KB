"""HTTP server: REST, raw pages, MCP over HTTP, auth, rate limit, ETag, demand log (docs/03 §3.5,
docs/10 M4-3, M4-4). Skipped when the [server] extra is not installed."""

import io
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("mcp.server.mcpserver", reason="needs mcp 2.x ([server] extra)")

from fastapi.testclient import TestClient

from kbcore.build import build_all
from kbserver.app import create_app
from kbserver.framing import NOTICE
from kbserver.keys import hash_key
from kbserver.ratelimit import RateLimiter
from kbserver.settings import Settings, SettingsError

KEY = "kbk_test-key"
MCP_HEADERS = {"accept": "application/json, text/event-stream"}


@pytest.fixture
def index_path(mini_kb: Path, tmp_path: Path) -> Path:
    return build_all(mini_kb, tmp_path / "out").index_path


class Server:
    def __init__(self, client: TestClient, log: io.StringIO) -> None:
        self.http = client
        self._log = log

    def log_lines(self) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self._log.getvalue().splitlines()]

    def mcp(self, method: str, params: dict[str, Any], **headers: str) -> Any:
        body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        return self.http.post("/mcp", json=body, headers={**MCP_HEADERS, **headers})


@pytest.fixture
def make_server(index_path: Path) -> Iterator[Any]:
    clients: list[TestClient] = []

    def make(**overrides: Any) -> Server:
        settings = Settings(index_path=index_path, allowed_hosts=("testserver",), **overrides)
        log = io.StringIO()
        client = TestClient(create_app(settings, log_stream=log))
        client.__enter__()  # runs the lifespan (MCP session manager)
        clients.append(client)
        return Server(client, log)

    yield make
    for c in clients:
        c.__exit__(None, None, None)


# ------------------------------------------------------------------------------- REST


def test_rest_search_is_framed_and_logged(make_server: Any) -> None:
    s = make_server()
    r = s.http.post("/api/v1/search", json={"query": "key value store", "kind": "component"})
    assert r.status_code == 200
    data = r.json()
    assert data["notice"] == NOTICE
    assert {h["entry"]["id"] for h in data["result"]["hits"]} == {"cachey", "storey"}
    (line,) = s.log_lines()
    assert line["event"] == "kb_query" and line["tool"] == "kb_search"
    assert line["interface"] == "rest" and line["client"] == "anonymous"
    assert line["status"] == "ok" and line["result_count"] == 2
    assert line["args"] == {"query": "key value store", "kind": "component", "limit": 10}
    assert line["build_id"] == data["result"]["build_id"]


def test_rest_errors(make_server: Any) -> None:
    s = make_server()
    missing = s.http.post("/api/v1/get", json={"id": "cachy"})
    assert missing.status_code == 404
    assert missing.json()["suggestions"] == ["cachey"]
    bad = s.http.post("/api/v1/search", json={"facets": {"colour": "red"}})
    assert bad.status_code == 400 and "unknown facet" in bad.json()["error"]
    assert s.http.post("/api/v1/tag", json={"term": "x", "extra": 1}).status_code == 422
    assert [x["status"] for x in s.log_lines()] == ["not_found", "invalid"]


def test_get_routes_use_build_id_as_etag(make_server: Any) -> None:
    s = make_server()
    r = s.http.get("/api/v1/entries/cachey", params={"sections": "what it is"})
    assert r.status_code == 200
    assert [x["name"] for x in r.json()["result"]["sections"]] == ["What it is"]
    build_id = r.json()["result"]["build_id"]
    assert r.headers["etag"] == f'"{build_id}"'
    again = s.http.get("/api/v1/entries/cachey", headers={"if-none-match": f'"{build_id}"'})
    assert again.status_code == 304 and again.content == b""
    stale = s.http.get("/api/v1/entries/cachey", headers={"if-none-match": '"old"'})
    assert stale.status_code == 200
    assert "etag" not in s.http.post("/api/v1/tag", json={"term": "cachey"}).headers


def test_raw_pages_and_llms_txt(make_server: Any) -> None:
    s = make_server()
    r = s.http.get("/raw/components/data/kv/cachey.md")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/markdown")
    assert r.text.startswith("---\nid: cachey\n")
    assert "[cachey](cachey.md)" in s.http.get("/raw/components/data/kv/").text
    assert s.http.get("/llms.txt").text.startswith("# System Design KB")
    assert s.http.get("/raw/components/nope.md").status_code == 404


def test_version_reports_index_build_id(make_server: Any) -> None:
    s = make_server(revision="abc123")
    body = s.http.get("/version").json()
    assert body["revision"] == "abc123"
    assert (
        body["build_id"]
        == s.http.post("/api/v1/tag", json={"term": "x"}).json()["result"]["build_id"]
    )


# -------------------------------------------------------------------------------- MCP over HTTP


def test_mcp_over_http(make_server: Any) -> None:
    s = make_server()
    r = s.mcp("tools/call", {"name": "kb_tag", "arguments": {"term": "lazy loading cache"}})
    assert r.status_code == 200
    result = r.json()["result"]
    assert result["isError"] is False
    assert result["structuredContent"]["notice"] == NOTICE
    assert result["structuredContent"]["result"]["entry"]["id"] == "cache-aside"
    (line,) = s.log_lines()
    assert (line["interface"], line["tool"], line["ids"][0]) == ("mcp", "kb_tag", "cache-aside")


def test_mcp_rejects_unknown_host(make_server: Any) -> None:
    s = make_server()
    r = s.mcp("tools/list", {}, host="evil.example")
    assert r.status_code == 421


# ------------------------------------------------------------------------------- access control


def test_api_keys_required_when_configured(make_server: Any) -> None:
    s = make_server(api_keys={hash_key(KEY): "alice"})
    assert s.http.get("/healthz").status_code == 200, "health stays public"
    for path in ("/api/v1/tree", "/raw/llms.txt", "/llms.txt"):
        r = s.http.get(path)
        assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer", path
    assert s.mcp("tools/list", {}).status_code == 401
    wrong = s.http.get("/api/v1/tree", headers={"authorization": "Bearer kbk_wrong"})
    assert wrong.status_code == 401
    ok = s.http.get("/api/v1/tree", headers={"authorization": f"Bearer {KEY}"})
    assert ok.status_code == 200
    (line,) = s.log_lines()
    assert line["client"] == "alice"
    assert KEY not in json.dumps(line) and hash_key(KEY) not in json.dumps(line)


def test_rate_limit_per_client(make_server: Any) -> None:
    s = make_server(
        api_keys={hash_key(KEY): "alice", hash_key("kbk_b"): "bob"}, rate_limit_per_minute=2
    )
    alice = {"authorization": f"Bearer {KEY}"}
    assert [s.http.get("/llms.txt", headers=alice).status_code for _ in range(3)] == [200, 200, 429]
    limited = s.http.get("/llms.txt", headers=alice)
    assert limited.status_code == 429 and int(limited.headers["retry-after"]) >= 1
    bob = s.http.get("/llms.txt", headers={"authorization": "Bearer kbk_b"})
    assert bob.status_code == 200, "each key has its own bucket"


def test_rate_limiter_refills() -> None:
    now = [0.0]
    limiter = RateLimiter(60, clock=lambda: now[0])  # 1 token per second, burst 60
    assert all(limiter.retry_after("a") == 0 for _ in range(60))
    assert limiter.retry_after("a") == 1
    now[0] += 1.0
    assert limiter.retry_after("a") == 0
    assert RateLimiter(0).retry_after("a") == 0, "0 disables the limit"


def test_settings_from_env() -> None:
    s = Settings.from_env(
        {"KB_API_KEYS": f"alice:{hash_key(KEY).upper()}", "KB_ALLOWED_HOSTS": "*"}
    )
    assert s.api_keys == {hash_key(KEY): "alice"} and s.auth_required
    assert s.allowed_hosts == ()
    assert not Settings.from_env({}).auth_required
    for bad in ({"KB_API_KEYS": "alice"}, {"KB_API_KEYS": "alice:abc"}, {"KB_RATE_LIMIT": "x"}):
        with pytest.raises(SettingsError):
            Settings.from_env(bad)
