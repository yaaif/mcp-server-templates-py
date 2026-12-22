"""OpenTelemetry export. The MCP SDK creates the spans for MCP requests and tool calls."""

from __future__ import annotations

from collections.abc import Callable

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import SERVICE_NAME, SERVICE_VERSION, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from .config import Settings


def setup_tracing(settings: Settings) -> Callable[[], None]:
    """Export traces to OTEL_EXPORTER_OTLP_ENDPOINT. Returns the function that flushes them."""
    if not settings.otel_enabled:
        return lambda: None
    resource = Resource.create(
        {SERVICE_NAME: settings.service_name, SERVICE_VERSION: settings.service_version}
    )
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    return provider.shutdown
