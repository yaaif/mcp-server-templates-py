"""What every tool call gets: the caller, a deadline and a log line."""

from __future__ import annotations

import logging
import time
from typing import Any

import anyio
from mcp.server.context import CallNext, HandlerResult, ServerRequestContext
from mcp.types import CallToolResult, TextContent

from .caller import Caller, current_caller, set_caller
from .config import Settings
from .errors import ErrorCode

logger = logging.getLogger(__name__)


class ToolCallMiddleware:
    """MCP middleware. It runs once per message, inside the SDK's own trace span.

    The caller comes from the HTTP request that carried this message, not from the one
    that opened the session, so callers sharing a session keep their own identity.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def __call__(self, ctx: ServerRequestContext[Any, Any], call_next: CallNext) -> HandlerResult:
        headers = getattr(ctx.request, "headers", {})
        set_caller(Caller.from_headers(headers, self._settings.default_tenant_id))
        if ctx.method != "tools/call":
            return await call_next(ctx)

        started = time.perf_counter()
        result: HandlerResult = None
        try:
            with anyio.fail_after(self._settings.mcp_tool_timeout_seconds):
                result = await call_next(ctx)
        except TimeoutError:
            text = f"{ErrorCode.TIMEOUT}: the tool did not finish in time"
            result = CallToolResult(content=[TextContent(type="text", text=text)], is_error=True)
        finally:
            self._log(ctx, result, started)
        return result

    @staticmethod
    def _log(ctx: ServerRequestContext[Any, Any], result: HandlerResult, started: float) -> None:
        # The SDK hands middleware the serialized result. No result means the call raised.
        ok = isinstance(result, dict) and not result.get("isError")
        caller = current_caller()
        # Arguments and results are not logged: they can hold customer data.
        logger.log(
            logging.INFO if ok else logging.WARNING,
            "tool call completed" if ok else "tool call failed",
            extra={
                "tool": (ctx.params or {}).get("name"),
                "duration_ms": round((time.perf_counter() - started) * 1000),
                "tenant_id": caller.tenant_id,
                "user_id": caller.user_id,
                "session_id": caller.session_id,
                "request_id": caller.request_id,
                "tool_call_id": caller.tool_call_id,
            },
        )
