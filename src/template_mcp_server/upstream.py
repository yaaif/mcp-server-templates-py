"""A small JSON client for the service your tools call."""

from __future__ import annotations

import logging
from typing import Any

import anyio
import httpx2

from .caller import current_caller
from .config import ConfigError, Settings
from .errors import CodedToolError, ErrorCode

logger = logging.getLogger(__name__)

AUTH_MODES = frozenset({"none", "static", "platform", "user"})
MAX_ATTEMPTS = 3


class UpstreamClient:
    """Calls UPSTREAM_BASE_URL with the credential chosen by UPSTREAM_AUTH_MODE.

    - ``static``: UPSTREAM_AUTH_TOKEN, a service credential for an external system.
    - ``platform``: the tenant API key (ymp-) bound to the request, or
      YAAIF_MCP_PLATFORM_API_KEY. Use it for YAA\\F platform APIs.
    - ``user``: the end user's own token. Use it only for a service that accepts tokens
      issued for YAA\\F; calls without a signed-in user fail.
    """

    def __init__(self, settings: Settings, transport: httpx2.AsyncBaseTransport | None = None) -> None:
        if settings.upstream_auth_mode not in AUTH_MODES:
            raise ConfigError(f"UPSTREAM_AUTH_MODE must be one of {', '.join(sorted(AUTH_MODES))}")
        if settings.upstream_auth_mode == "static" and not settings.upstream_auth_token:
            raise ConfigError("UPSTREAM_AUTH_MODE=static needs UPSTREAM_AUTH_TOKEN")
        self._mode = settings.upstream_auth_mode
        self._token = settings.upstream_auth_token
        # Redirects stay off: one could carry the credential to another host.
        self._http = httpx2.AsyncClient(
            base_url=settings.upstream_base_url, timeout=20.0, follow_redirects=False, transport=transport
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def get_json(self, path: str, params: dict[str, str]) -> Any:
        """Read JSON from the upstream service.

        Temporary failures are retried, because a GET is safe to repeat. Do not copy
        that to writes unless the upstream accepts an idempotency key.
        """
        headers = self._auth_headers()
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = await self._http.get(path.lstrip("/"), params=params, headers=headers)
            except httpx2.TransportError as exc:
                logger.warning("upstream request failed", extra={"attempt": attempt, "error": repr(exc)})
                failure = "the upstream service could not be reached"
            else:
                if response.is_success:
                    return self._decode(response)
                failure = self._failure(response)
            if attempt < MAX_ATTEMPTS:
                await anyio.sleep(0.2 * attempt)
        raise CodedToolError(ErrorCode.UPSTREAM_ERROR, failure)

    def _auth_headers(self) -> dict[str, str]:
        caller = current_caller()
        if self._mode == "none":
            return {}
        if self._mode == "static":
            return {"Authorization": f"Bearer {self._token}"}
        if self._mode == "platform":
            token, problem = caller.platform_key or self._token, "no platform API key is bound to this server"
        else:
            token, problem = caller.user_token, "this tool needs a signed-in user"
        if not token:
            raise CodedToolError(ErrorCode.DENIED, problem)
        return {"Authorization": f"Bearer {token}", "X-Tenant-ID": caller.tenant_id}

    @staticmethod
    def _failure(response: httpx2.Response) -> str:
        """Raise for a permanent failure; return the message of a temporary one."""
        status = response.status_code
        if status == 404:
            raise CodedToolError(ErrorCode.NOT_FOUND, "the requested record does not exist")
        if status in {401, 403}:
            raise CodedToolError(ErrorCode.DENIED, "the upstream service refused access")
        # The body goes to the log only: it may hold internal details.
        logger.warning("upstream error", extra={"status": status, "body": response.text[:500]})
        message = f"the upstream service returned HTTP {status}"
        if status != 429 and status < 500:
            raise CodedToolError(ErrorCode.UPSTREAM_ERROR, message)
        return message

    @staticmethod
    def _decode(response: httpx2.Response) -> Any:
        try:
            return response.json()
        except ValueError:
            raise CodedToolError(
                ErrorCode.UPSTREAM_ERROR, "the upstream service returned invalid JSON"
            ) from None
