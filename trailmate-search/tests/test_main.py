"""`trailmate-search` (main): which event loop uvicorn gets, per platform.

psycopg's async mode (the pgvector backend's connection pool) refuses Windows' default
ProactorEventLoop, and the pool opens lazily, so the service would start and then answer
every request with a 500. On Windows, main must hand uvicorn a SelectorEventLoop.
"""

import asyncio
from typing import Any

import pytest
import uvicorn
from uvicorn.config import Config

from trailmate_search import main


def captured_run_kwargs(monkeypatch: pytest.MonkeyPatch, platform: str) -> dict[str, Any]:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr("sys.platform", platform)
    monkeypatch.setattr(uvicorn, "run", lambda app, **kwargs: calls.append(kwargs))
    main()
    assert len(calls) == 1
    return calls[0]


def test_windows_gets_a_selector_event_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    kwargs = captured_run_kwargs(monkeypatch, "win32")

    # Resolve the setting exactly as uvicorn will, and build the loop it would run.
    factory = Config(app="trailmate_search.api:app", loop=kwargs["loop"]).get_loop_factory()
    assert factory is not None
    loop = factory()
    try:
        assert isinstance(loop, asyncio.SelectorEventLoop)
    finally:
        loop.close()


def test_other_platforms_keep_uvicorns_default_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    assert captured_run_kwargs(monkeypatch, "darwin").get("loop", "auto") == "auto"
