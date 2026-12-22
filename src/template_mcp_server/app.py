"""Assembles the MCP server and its HTTP endpoints."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from .config import Settings
from .instrumentation import ToolCallMiddleware
from .items import HTTPItemStore, ItemStore, MemoryItemStore
from .middleware import BearerAuthMiddleware, RequestLoggingMiddleware, TrailingSlashMiddleware
from .tools import INSTRUCTIONS, register_tools
from .upstream import UpstreamClient

logger = logging.getLogger(__name__)


def create_app(settings: Settings, items: ItemStore | None = None) -> Starlette:
    """Build the ASGI app. Tests pass their own item store."""
    upstream: UpstreamClient | None = None
    if items is None and settings.upstream_base_url:
        upstream = UpstreamClient(settings)
        items = HTTPItemStore(upstream)
    elif items is None:
        logger.info("UPSTREAM_BASE_URL is empty: template_list_items serves sample data")
        items = MemoryItemStore()

    server = MCPServer(
        settings.service_name,
        version=settings.service_version,
        instructions=INSTRUCTIONS,
        log_level=None,  # logging is configured in main
        middleware=[ToolCallMiddleware(settings)],
    )
    register_tools(server, items)

    # Refuses requests from web pages that are not listed, which also stops DNS
    # rebinding. The Host header is not checked: behind a Service it varies.
    security = TransportSecuritySettings(
        validate_host=False, allowed_origins=list(settings.mcp_allowed_origins)
    )
    streamable = server.streamable_http_app(
        streamable_http_path=settings.mcp_path,
        stateless_http=settings.mcp_stateless,
        transport_security=security,
    )

    async def healthz(_: Request) -> JSONResponse:
        # Does not check the upstream: a slow upstream must not restart the pod.
        return JSONResponse(
            {
                "status": "ok",
                "service": settings.service_name,
                "service_version": settings.service_version,
                "platform_version": settings.platform_version,
            }
        )

    routes = [Route("/healthz", healthz), *streamable.routes]
    paths = {settings.mcp_path}
    if settings.mcp_sse_enabled:
        # Messages are posted below the stream's path, so one ingress rule covers both.
        sse = server.sse_app(
            sse_path=settings.mcp_sse_path,
            message_path=f"{settings.mcp_sse_path}/messages/",
            transport_security=security,
        )
        routes.extend(sse.routes)
        paths.add(settings.mcp_sse_path)

    @asynccontextmanager
    async def lifespan(_: Starlette) -> AsyncIterator[None]:
        try:
            async with server.session_manager.run():
                yield
        finally:
            if upstream:
                await upstream.aclose()

    return Starlette(
        routes=routes,
        lifespan=lifespan,
        middleware=[
            Middleware(RequestLoggingMiddleware),
            Middleware(BearerAuthMiddleware, token=settings.mcp_auth_bearer_token),
            Middleware(TrailingSlashMiddleware, paths=frozenset(paths)),
        ],
    )
