"""Shared Phase 4 instrumentation for every TrailMate service."""

from trailmate_observability.logs import configure_logging, get_logger
from trailmate_observability.request_id import (
    REQUEST_ID_HEADER,
    RequestIdMiddleware,
    current_request_id,
    outgoing_headers,
)
from trailmate_observability.tracing import RequestTrace, Tracing

__all__ = [
    "REQUEST_ID_HEADER",
    "RequestIdMiddleware",
    "RequestTrace",
    "Tracing",
    "configure_logging",
    "current_request_id",
    "get_logger",
    "outgoing_headers",
]
