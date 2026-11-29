"""Structured JSON logging.

Every line is one JSON object with `service`, `level`, `timestamp`, `event` and, during a
request, `request_id`. Lines from plain `logging` (uvicorn, httpx, Phase 1's logger) go
through the same formatter, so one grep for a request id finds a request's whole trail.

Rule kept from Phase 1: log metadata (ids, routes, counts, timings), never user or model text.
"""

import logging
import sys
from typing import IO, Any

import structlog
from structlog.typing import EventDict, Processor, WrappedLogger


def _add_service(service: str) -> Processor:
    def add(_: WrappedLogger, __: str, event: EventDict) -> EventDict:
        event.setdefault("service", service)
        return event

    return add


def configure_logging(
    service: str, level: str = "INFO", *, json: bool = True, stream: IO[str] | None = None
) -> None:
    """Send structlog and standard-library logging through one JSON (or console) renderer."""
    shared: list[Processor] = [
        structlog.contextvars.merge_contextvars,  # adds request_id bound by the middleware
        _add_service(service),
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    renderer: Processor = (
        structlog.processors.JSONRenderer() if json else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=[*shared, structlog.processors.format_exc_info],
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.format_exc_info,
            renderer,
        ],
    )
    handler = logging.StreamHandler(stream or sys.stdout)
    handler.setFormatter(formatter)
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    # uvicorn installs its own handlers; route them through ours instead. Its access log is
    # replaced by the middleware's `http_request` line, which also carries the request id.
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    logging.getLogger("uvicorn.access").disabled = True
    for noisy in ("httpx", "httpx2", "httpcore", "openai", "opentelemetry", "langfuse"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str) -> Any:
    """A structlog logger: `log.info("event_name", key=value, ...)`."""
    return structlog.get_logger(name)
