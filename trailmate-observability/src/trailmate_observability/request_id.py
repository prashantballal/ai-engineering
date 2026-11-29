"""Request-ID correlation across services.

The first service a request reaches (the agent, or the Phase 1 workflow) creates an id. Every
outgoing HTTP call forwards it in `X-Request-ID`, and every service binds it to its logs, so
agent → search → embedder lines for one chat message all share it.
"""

import re
import time
import uuid
from contextvars import ContextVar

import structlog
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

REQUEST_ID_HEADER = "X-Request-ID"
# Ids from other callers are echoed into logs and headers, so accept only a safe alphabet.
_SAFE_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")
_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
_access_log = structlog.get_logger("http")


def current_request_id() -> str | None:
    return _request_id.get()


def outgoing_headers() -> dict[str, str]:
    """Headers to forward on a call to another TrailMate service."""
    rid = _request_id.get()
    return {REQUEST_ID_HEADER: rid} if rid else {}


class RequestIdMiddleware:
    """Pure ASGI (not BaseHTTPMiddleware), so it never buffers a streaming response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = dict(scope["headers"]).get(REQUEST_ID_HEADER.lower().encode(), b"")
        text = incoming.decode("latin-1")
        rid = text if _SAFE_ID.fullmatch(text) else uuid.uuid4().hex
        token = _request_id.set(rid)
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=rid)
        status, started = 500, time.perf_counter()

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = rid
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            log = _access_log.debug if scope["path"] == "/health" else _access_log.info
            log(
                "http_request",
                method=scope["method"],
                path=scope["path"],
                status=status,
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
            )
            structlog.contextvars.clear_contextvars()
            _request_id.reset(token)
