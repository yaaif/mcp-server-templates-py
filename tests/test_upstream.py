from __future__ import annotations

import httpx2
import pytest

from template_mcp_server.caller import Caller, set_caller
from template_mcp_server.config import ConfigError, Settings
from template_mcp_server.errors import CodedToolError, ErrorCode
from template_mcp_server.upstream import UpstreamClient

pytestmark = pytest.mark.anyio


class Upstream:
    """Answers with the given statuses in turn and records the requests."""

    def __init__(self, *statuses: int) -> None:
        self.statuses = list(statuses)
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        status = self.statuses.pop(0) if self.statuses else 200
        body = {"ok": True} if status == 200 else {"detail": "internal secret"}
        return httpx2.Response(status, json=body, headers={"Location": "https://other.example/"})


def client(upstream: Upstream, mode: str = "none", token: str = "") -> UpstreamClient:
    settings = Settings(
        upstream_base_url="https://api.example/v1", upstream_auth_mode=mode, upstream_auth_token=token
    )
    return UpstreamClient(settings, transport=httpx2.MockTransport(upstream))


@pytest.mark.parametrize(
    ("mode", "token", "caller", "expected"),
    [
        ("none", "", Caller(user_token="jwt"), None),
        ("static", "service", Caller(user_token="jwt"), "Bearer service"),
        ("platform", "ymp-env", Caller(), "Bearer ymp-env"),
        ("platform", "ymp-env", Caller(platform_key="ymp-bound"), "Bearer ymp-bound"),
        ("user", "", Caller(user_token="jwt"), "Bearer jwt"),
    ],
)
async def test_sends_only_the_chosen_credential(
    mode: str, token: str, caller: Caller, expected: str | None
) -> None:
    set_caller(caller)
    upstream = Upstream()
    assert await client(upstream, mode, token).get_json("/items", {"q": "a"}) == {"ok": True}
    request = upstream.requests[0]
    assert request.headers.get("authorization") == expected
    assert str(request.url) == "https://api.example/v1/items?q=a"


async def test_user_mode_needs_a_user() -> None:
    set_caller(Caller())
    with pytest.raises(CodedToolError) as caught:
        await client(Upstream(), "user").get_json("items", {})
    assert caught.value.code == ErrorCode.DENIED


async def test_retries_temporary_failures() -> None:
    upstream = Upstream(503, 429)
    assert await client(upstream).get_json("items", {}) == {"ok": True}
    assert len(upstream.requests) == 3


@pytest.mark.parametrize(
    ("status", "code", "attempts"),
    [(404, "NOT_FOUND", 1), (403, "DENIED", 1), (400, "UPSTREAM_ERROR", 1), (302, "UPSTREAM_ERROR", 1),
     (500, "UPSTREAM_ERROR", 3)],
)  # fmt: skip
async def test_failures_do_not_leak_the_body(status: int, code: str, attempts: int) -> None:
    upstream = Upstream(*[status] * 3)
    with pytest.raises(CodedToolError) as caught:
        await client(upstream).get_json("items", {})
    assert caught.value.code == code
    assert "secret" not in str(caught.value)
    assert len(upstream.requests) == attempts


def test_static_mode_needs_a_token() -> None:
    with pytest.raises(ConfigError):
        client(Upstream(), "static")
