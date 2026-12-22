"""Command line entry point."""

from __future__ import annotations

import logging
import sys

import uvicorn

from .app import create_app
from .config import ConfigError, load_settings
from .logs import configure_logging
from .telemetry import setup_tracing

logger = logging.getLogger(__name__)


def main() -> None:
    try:
        settings = load_settings()
        configure_logging(settings.service_name, settings.log_level, settings.log_format)
        app = create_app(settings)
    except ConfigError as exc:
        sys.exit(f"invalid configuration: {exc}")

    if not settings.mcp_auth_bearer_token:
        logger.warning(
            "MCP_AUTH_BEARER_TOKEN is empty: any client that can reach this server can call its tools"
        )
    flush_traces = setup_tracing(settings)
    try:
        uvicorn.run(
            app,
            host=settings.http_host,
            port=settings.port,
            log_config=None,  # use the logging configured above
            access_log=False,  # RequestLoggingMiddleware does this
            # Open event streams never finish by themselves; they are closed after this time.
            timeout_graceful_shutdown=settings.shutdown_grace_seconds,
        )
    finally:
        flush_traces()


if __name__ == "__main__":
    main()
