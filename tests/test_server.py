"""End-to-end tests over both transports."""

from __future__ import annotations

import logging

import anyio
import httpx2
import pytest
from conftest import TOKEN, Connect, running_server

from template_mcp_server.config import Settings
from template_mcp_server.items import ItemPage

pytestmark = pytest.mark.anyio


async def test_lists_tools_with_descriptions_and_annotations(base_url: str, connect: Connect) -> None:
    async with connect(base_url) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert set(tools) == {"template_ping", "template_echo", "template_list_items"}
    for tool in tools.values():
        assert tool.description and tool.annotations and tool.annotations.read_only_hint
        assert tool.output_schema


async def test_tool_sees_the_caller(base_url: str, connect: Connect) -> None:
    async with connect(base_url, X_Tenant_ID="tenant-a") as client:
        result = await client.call_tool("template_ping", {})
    assert result.structured_content["message"] == "pong"
    assert result.structured_content["tenant_id"] == "tenant-a"


async def test_pages_through_items(base_url: str, connect: Connect) -> None:
    async with connect(base_url) as client:
        first = (await client.call_tool("template_list_items", {"limit": 2})).structured_content
        rest = await client.call_tool("template_list_items", {"limit": 2, "cursor": first["next_cursor"]})
    assert [item["name"] for item in first["items"]] == ["Bearing", "Gasket"]
    assert [item["name"] for item in rest.structured_content["items"]] == ["Gear"]
    assert rest.structured_content["next_cursor"] is None


@pytest.mark.parametrize(
    ("tool", "arguments", "expected"),
    [
        ("template_echo", {"text": ""}, "text"),
        ("template_list_items", {"limit": 1000}, "limit"),
        ("template_list_items", {"cursor": "x"}, "INVALID_INPUT: cursor is not valid"),
    ],
)
async def test_bad_arguments_are_explained(
    base_url: str, connect: Connect, tool: str, arguments: dict[str, object], expected: str
) -> None:
    async with connect(base_url) as client:
        result = await client.call_tool(tool, arguments)
    assert result.is_error
    assert expected in result.content[0].text


class BrokenStore:
    async def list(self, query: str, cursor: str, limit: int) -> ItemPage:
        if query == "slow":
            await anyio.sleep(30)
        raise RuntimeError("password=hunter2")


async def test_failures_are_logged_but_not_shown(connect: Connect, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    settings = Settings(mcp_auth_bearer_token=TOKEN, mcp_tool_timeout_seconds=0.3)
    with running_server(settings, BrokenStore()) as url:
        async with connect(url, X_Request_ID="req-1") as client:
            broken = await client.call_tool("template_list_items", {})
            slow = await client.call_tool("template_list_items", {"query": "slow"})
            healthy = await client.call_tool("template_ping", {})
    assert broken.is_error and "hunter2" not in broken.content[0].text
    assert slow.is_error and slow.content[0].text.startswith("TIMEOUT")
    assert not healthy.is_error
    assert "hunter2" in caplog.text

    calls = [record for record in caplog.records if record.name.endswith("instrumentation")]
    assert [record.message for record in calls] == ["tool call failed"] * 2 + ["tool call completed"]
    assert calls[0].tool == "template_list_items"
    assert calls[0].request_id == "req-1"


async def test_requests_need_the_token(base_url: str) -> None:
    async with httpx2.AsyncClient(base_url=base_url) as http:
        for path in ("/mcp", "/mcp/", "/sse", "/sse/messages/"):
            assert (await http.post(path)).status_code == 401, path
            wrong = await http.post(path, headers={"Authorization": "Bearer nöpe".encode()})
            assert wrong.status_code == 401, path
        health = await http.get("/healthz")
    assert health.json()["status"] == "ok"


async def test_trailing_slash_and_foreign_origins(base_url: str) -> None:
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1"},
        },
    }
    headers = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/json, text/event-stream"}
    async with httpx2.AsyncClient(base_url=base_url, headers=headers) as http:
        assert (await http.post("/mcp/", json=body)).status_code == 200
        foreign = await http.post("/mcp", json=body, headers={"Origin": "https://evil.example"})
    assert foreign.status_code == 403


async def test_sse_can_be_turned_off() -> None:
    with running_server(Settings(mcp_sse_enabled=False)) as url:
        async with httpx2.AsyncClient() as http:
            assert (await http.get(f"{url}/sse")).status_code == 404
