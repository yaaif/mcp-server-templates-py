"""Settings, read once from the environment at startup."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


class ConfigError(ValueError):
    """A setting that cannot work. Raised at startup rather than on the first request."""


@dataclass(frozen=True)
class Settings:
    http_host: str = "0.0.0.0"  # noqa: S104 - the server runs in a container
    port: int = 8096
    service_name: str = "template-mcp-service"
    service_version: str = "0.2.0"
    platform_version: str = ""

    mcp_path: str = "/mcp"
    mcp_stateless: bool = True
    mcp_sse_enabled: bool = True
    mcp_sse_path: str = "/sse"
    mcp_tool_timeout_seconds: float = 60.0
    mcp_auth_bearer_token: str = ""
    mcp_allowed_origins: tuple[str, ...] = ()
    default_tenant_id: str = ""

    upstream_base_url: str = ""
    upstream_auth_mode: str = "none"
    upstream_auth_token: str = ""

    log_level: str = "INFO"
    log_format: str = "json"
    shutdown_grace_seconds: int = 10
    otel_enabled: bool = False

    def __post_init__(self) -> None:
        if self.mcp_sse_enabled and self.mcp_sse_path == self.mcp_path:
            raise ConfigError(f"MCP_PATH and MCP_SSE_PATH must differ, both are {self.mcp_path}")
        if {"/", "/healthz"} & {self.mcp_path, self.mcp_sse_path}:
            raise ConfigError("MCP paths must not be / or /healthz")
        if self.mcp_tool_timeout_seconds <= 0:
            raise ConfigError("MCP_TOOL_TIMEOUT_SECONDS must be positive")


def load_settings() -> Settings:
    load_dotenv(".env")  # optional; real environment variables win
    default = Settings()
    auth_mode = _text("UPSTREAM_AUTH_MODE", "none").lower()
    token_key = "YAAIF_MCP_PLATFORM_API_KEY" if auth_mode == "platform" else "UPSTREAM_AUTH_TOKEN"
    return Settings(
        http_host=_text("HTTP_HOST", default.http_host),
        port=int(_number("PORT", default.port)),
        service_name=_text("SERVICE_NAME", default.service_name),
        service_version=_text("SERVICE_VERSION", default.service_version),
        platform_version=_text("PLATFORM_VERSION", ""),
        mcp_path=_path("MCP_PATH", default.mcp_path),
        mcp_stateless=_flag("MCP_STATELESS", default.mcp_stateless),
        mcp_sse_enabled=_flag("MCP_SSE_ENABLED", default.mcp_sse_enabled),
        mcp_sse_path=_path("MCP_SSE_PATH", default.mcp_sse_path),
        mcp_tool_timeout_seconds=_number("MCP_TOOL_TIMEOUT_SECONDS", default.mcp_tool_timeout_seconds),
        mcp_auth_bearer_token=_text("MCP_AUTH_BEARER_TOKEN", ""),
        mcp_allowed_origins=tuple(filter(None, map(str.strip, _text("MCP_ALLOWED_ORIGINS", "").split(",")))),
        default_tenant_id=_text("DEFAULT_TENANT_ID", ""),
        upstream_base_url=_text("UPSTREAM_BASE_URL", ""),
        upstream_auth_mode=auth_mode,
        upstream_auth_token=_text(token_key, ""),
        log_level=_text("LOG_LEVEL", default.log_level).upper(),
        log_format=_text("LOG_FORMAT", default.log_format).lower(),
        shutdown_grace_seconds=int(_number("SHUTDOWN_GRACE_SECONDS", default.shutdown_grace_seconds)),
        otel_enabled=_flag("OTEL_ENABLED", default.otel_enabled),
    )


def _text(key: str, default: str) -> str:
    return os.getenv(key, "").strip() or default


def _number(key: str, default: float) -> float:
    raw = _text(key, "")
    try:
        return float(raw) if raw else default
    except ValueError:
        raise ConfigError(f"{key} must be a number, got {raw!r}") from None


def _flag(key: str, default: bool) -> bool:
    raw = _text(key, "").lower()
    if raw in {"", "1", "true", "yes", "on", "0", "false", "no", "off"}:
        return raw in {"1", "true", "yes", "on"} if raw else default
    raise ConfigError(f"{key} must be true or false, got {raw!r}")


def _path(key: str, default: str) -> str:
    return "/" + _text(key, default).strip("/")
