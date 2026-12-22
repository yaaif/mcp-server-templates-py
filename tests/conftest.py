"""Runs the real app on a local port, so tests use the same path as an agent."""

from __future__ import annotations

import socket
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager, contextmanager

import httpx2
import pytest
import uvicorn
from mcp import Client
from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamable_http_client

from template_mcp_server.app import create_app
from template_mcp_server.config import Settings
from template_mcp_server.items import ItemStore

TOKEN = "test-token"
Connect = Callable[..., AbstractAsyncContextManager[Client]]


@contextmanager
def running_server(settings: Settings, items: ItemStore | None = None) -> Iterator[str]:
    """Serve the app and yield its base URL."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        config = uvicorn.Config(
            create_app(settings, items), log_config=None, lifespan="on", timeout_graceful_shutdown=1
        )
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        deadline = time.monotonic() + 10
        while not server.started:
            assert thread.is_alive() and time.monotonic() < deadline, "the server did not start"
            time.sleep(0.01)
        try:
            yield f"http://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join(10)


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="session")
def base_url() -> Iterator[str]:
    with running_server(Settings(mcp_auth_bearer_token=TOKEN)) as url:
        yield url


@asynccontextmanager
async def _streamable(base_url: str, headers: dict[str, str]):
    async with httpx2.AsyncClient(headers=headers) as http:
        async with Client(streamable_http_client(f"{base_url}/mcp", http_client=http)) as client:
            yield client


@asynccontextmanager
async def _sse(base_url: str, headers: dict[str, str]):
    async with Client(sse_client(f"{base_url}/sse", headers=headers)) as client:
        yield client


@pytest.fixture(params=["streamable", "sse"])
def connect(request: pytest.FixtureRequest) -> Connect:
    """Open a client session over each transport in turn."""
    transport = {"streamable": _streamable, "sse": _sse}[request.param]

    def open_session(base_url: str, **headers: str) -> AbstractAsyncContextManager[Client]:
        named = {name.replace("_", "-"): value for name, value in headers.items()}
        return transport(base_url, {"Authorization": f"Bearer {TOKEN}", **named})

    return open_session
