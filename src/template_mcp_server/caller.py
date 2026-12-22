"""The identity and correlation headers YAA\\F attaches to every MCP request."""

from __future__ import annotations

from collections.abc import Mapping
from contextvars import ContextVar
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Caller:
    """Who is behind the current tool call.

    These values are only as trustworthy as the connection: any client that can reach
    the endpoint can send them. Set MCP_AUTH_BEARER_TOKEN before using ``tenant_id`` or
    ``user_id`` for an access decision.
    """

    tenant_id: str = ""
    user_id: str = ""
    user_email: str = ""
    session_id: str = ""
    session_channel: str = ""
    agent_id: str = ""
    skill_id: str = ""
    request_id: str = ""
    tool_call_id: str = ""
    # The end user's own token. Empty for ambient and scheduled runs.
    user_token: str = field(default="", repr=False)
    # A tenant API key (ymp-) bound to this MCP server.
    platform_key: str = field(default="", repr=False)

    @classmethod
    def from_headers(cls, headers: Mapping[str, str], default_tenant_id: str = "") -> Caller:
        """Read the caller from request headers.

        ``Authorization`` is deliberately ignored: it authenticates the client to this
        server and must never be passed on to another service.
        """

        def get(name: str) -> str:
            return headers.get(name, "").strip()

        return cls(
            tenant_id=get("x-tenant-id") or default_tenant_id,
            user_id=get("x-user-id"),
            user_email=get("x-user-email"),
            session_id=get("x-session-id"),
            session_channel=get("x-session-channel"),
            agent_id=get("x-agent-id"),
            skill_id=get("x-skill-id"),
            request_id=get("x-request-id"),
            tool_call_id=get("x-tool-call-id"),
            user_token=bearer_token(get("x-upstream-authorization")),
            platform_key=get("x-yaaif-platform-key"),
        )


def bearer_token(value: str) -> str:
    """Return the token of a ``Bearer <token>`` value, or an empty string."""
    scheme, _, token = value.strip().partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


_current: ContextVar[Caller] = ContextVar("caller", default=Caller())  # noqa: B039 - frozen


def current_caller() -> Caller:
    """Return the caller of the current tool call."""
    return _current.get()


def set_caller(caller: Caller) -> None:
    """Set the caller for the current MCP message. Called by the server middleware."""
    _current.set(caller)
