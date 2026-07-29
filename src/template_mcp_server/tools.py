from __future__ import annotations

from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

from .config import Settings
from .errors import ERROR_CODES, ensure
from .platform_oauth import PlatformOAuthTokenCache
from .telemetry import start_span


def template_ping(message: str = "pong", include_timestamp: bool = False) -> dict:
    payload: dict[str, object] = {"message": message}
    if include_timestamp:
        payload["timestamp"] = datetime.now(tz=timezone.utc).isoformat()
    now = datetime.now(tz=timezone.utc)
    payload["_server_date"] = now.date().isoformat()
    payload["_server_weekday"] = now.strftime("%A")
    return payload


def template_echo(text: str) -> dict:
    ensure(
        bool(str(text).strip()),
        ERROR_CODES.INVALID_INPUT,
        "text must be a non-empty string",
        {"field": "text"},
    )
    return {
        "text": text,
        "length": len(text),
    }


def register_tools(
    server: FastMCP,
    settings: Settings,
    oauth: PlatformOAuthTokenCache | None = None,
) -> None:
    _ = settings
    token_cache = oauth or PlatformOAuthTokenCache()

    def traced_template_ping(message: str = "pong", include_timestamp: bool = False) -> dict:
        with start_span(
            "template.tool.execute",
            {"mcp.tool.name": "template_ping"},
        ):
            payload = template_ping(message=message, include_timestamp=include_timestamp)
            payload["platform_oauth_configured"] = token_cache.configured()
            return payload

    def traced_template_echo(text: str) -> dict:
        with start_span(
            "template.tool.execute",
            {"mcp.tool.name": "template_echo"},
        ):
            # ToolError carries stable codes for MCP clients (no raw stack traces).
            return template_echo(text=text)

    server.tool(
        name="template_ping",
        description="Basic connectivity and heartbeat-style check.",
    )(traced_template_ping)
    server.tool(
        name="template_echo",
        description="Echo back the provided text.",
    )(traced_template_echo)
