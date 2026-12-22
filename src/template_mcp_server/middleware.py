"""HTTP middleware, written as plain ASGI.

Starlette's BaseHTTPMiddleware is avoided on purpose: it sits between the server and
long-lived event streams and gets client disconnects wrong.
"""

from __future__ import annotations

import hmac
import logging
import time

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .caller import bearer_token

logger = logging.getLogger(__name__)


class BearerAuthMiddleware:
    """Requires MCP_AUTH_BEARER_TOKEN on every path except /healthz."""

    def __init__(self, app: ASGIApp, token: str) -> None:
        self._app = app
        self._token = token.encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and self._token and scope["path"] != "/healthz":
            provided = bearer_token(Headers(scope=scope).get("authorization", ""))
            if not hmac.compare_digest(provided.encode(), self._token):
                response = JSONResponse(
                    {"error": "unauthorized"}, status_code=401, headers={"WWW-Authenticate": "Bearer"}
                )
                await response(scope, receive, send)
                return
        await self._app(scope, receive, send)


class TrailingSlashMiddleware:
    """Serves /mcp/ as /mcp without a redirect: some clients drop the body on a redirect."""

    def __init__(self, app: ASGIApp, paths: frozenset[str]) -> None:
        self._app = app
        self._paths = paths

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"].rstrip("/") in self._paths:
            path = scope["path"].rstrip("/")
            scope = {**scope, "path": path, "raw_path": path.encode()}
        await self._app(scope, receive, send)


class RequestLoggingMiddleware:
    """Logs one line per request. For an event stream, that is when it ends."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        started = time.perf_counter()
        status = 0

        async def send_and_note_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self._app(scope, receive, send_and_note_status)
        finally:
            level = logging.DEBUG if scope["path"] == "/healthz" else logging.INFO
            logger.log(
                level,
                "http request completed",
                extra={
                    "method": scope["method"],
                    "path": scope["path"],
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started) * 1000),
                    "request_id": Headers(scope=scope).get("x-request-id", ""),
                },
            )
