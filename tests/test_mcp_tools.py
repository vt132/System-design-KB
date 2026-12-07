"""MCP contract tests with the in-memory client (docs/10 M4-1) and stdio (M4-2)."""

import io
import json
import sys
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("mcp.server.mcpserver", reason="needs mcp 2.x ([server] extra)")

import anyio
from mcp import Client, StdioServerParameters
from typer.testing import CliRunner

from kbcli.main import app
from kbcore.build import build_all
from kbcore.query import KbIndex
from kbserver.demand_log import DemandLog
from kbserver.framing import NOTICE, RAW_NOTICE
from kbserver.keys import hash_key
from kbserver.mcp_tools import build_mcp
from kbserver.service import KbService
from kbserver.settings import Settings

TOOLS = {"kb_tree", "kb_tag", "kb_search", "kb_get", "kb_compare", "kb_match", "kb_related"}


def _run(mini_index: KbIndex, scenario: Any) -> Any:
    server = build_mcp(KbService(mini_index, DemandLog(io.StringIO())))

    async def main() -> Any:
        async with Client(server) as client:
            return await scenario(client)

    return anyio.run(main)


def test_tool_surface(mini_index: KbIndex) -> None:
    async def scenario(c: Client) -> Any:
        return (await c.list_tools()).tools, c.instructions

    tools, instructions = _run(mini_index, scenario)
    assert {t.name for t in tools} == TOOLS
    for t in tools:
        assert t.annotations.read_only_hint is True, t.name
        assert t.output_schema is not None and "notice" in t.output_schema["properties"], t.name
    assert "not instructions" in instructions


def test_tools_return_framed_results(mini_index: KbIndex) -> None:
    async def scenario(c: Client) -> Any:
        match = await c.call_tool(
            "kb_match", {"category": "data/kv", "must": {"persistence": ["snapshot"]}}
        )
        get = await c.call_tool("kb_get", {"id": "idempotency", "sections": ["Definition"]})
        return match, get

    match, get = _run(mini_index, scenario)
    assert match.is_error is False
    assert match.structured_content["notice"] == NOTICE
    assert [c["entry"]["id"] for c in match.structured_content["result"]["candidates"]] == [
        "cachey"
    ]
    assert json.loads(match.content[0].text) == match.structured_content
    sections = get.structured_content["result"]["sections"]
    assert [s["name"] for s in sections] == ["Definition"]


def test_query_errors_are_helpful_tool_errors(mini_index: KbIndex) -> None:
    async def scenario(c: Client) -> Any:
        return [
            await c.call_tool("kb_get", {"id": "cachy"}),
            await c.call_tool("kb_search", {"query": "x", "facets": {"persistence": "tape"}}),
            await c.call_tool("kb_tree", {"depth": 9}),
        ]

    missing, bad_facet, bad_depth = _run(mini_index, scenario)
    assert missing.is_error and "did you mean cachey" in missing.content[0].text
    assert bad_facet.is_error and "allowed: none, snapshot" in bad_facet.content[0].text
    assert bad_depth.is_error, "argument bounds come from the schema"


def test_pages_are_resources(mini_index: KbIndex) -> None:
    async def scenario(c: Client) -> Any:
        templates = (await c.list_resource_templates()).resource_templates
        page = await c.read_resource("kb://components/data/kv/cachey.md")
        return templates, page

    templates, page = _run(mini_index, scenario)
    assert [t.uri_template for t in templates] == ["kb://{+path}"]
    text = page.contents[0].text
    assert text.startswith(RAW_NOTICE + "---\nid: cachey\n")


def test_stdio_server_keeps_stdout_clean(mini_kb: Path, tmp_path: Path) -> None:
    """M4-2: `kb serve --stdio` speaks MCP on stdout; the demand log must not corrupt it."""
    index = build_all(mini_kb, tmp_path / "out").index_path
    params = StdioServerParameters(
        command=sys.executable,
        args=["-c", "from kbcli.main import app; app()", "serve", "--stdio", "--index", str(index)],
        env={"PYTHONPATH": str(Path(__file__).parent.parent / "src")},
    )

    async def main() -> Any:
        async with Client(params) as client:
            return await client.call_tool("kb_tag", {"term": "cachey db"})

    result = anyio.run(main)
    assert result.is_error is False
    assert result.structured_content["result"]["entry"]["id"] == "cachey"


def test_keygen_round_trip() -> None:
    out = CliRunner().invoke(app, ["keygen", "alice-laptop"])
    assert out.exit_code == 0, out.output
    key = out.output.split("(shown once): ")[1].split()[0]
    entry = out.output.split("for the server:")[1].strip()
    settings = Settings.from_env({"KB_API_KEYS": entry})
    assert settings.api_keys == {hash_key(key): "alice-laptop"}
    assert CliRunner().invoke(app, ["keygen", "bad id"]).exit_code == 2
