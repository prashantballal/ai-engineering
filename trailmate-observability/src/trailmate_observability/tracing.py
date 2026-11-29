"""Langfuse tracing for a LangGraph run, keyed by the request id.

One chat request = one Langfuse trace whose trace id IS the request id (both are 32 hex
characters), so a log line's `request_id` finds the trace and the trace finds the logs.
The session id is the conversation's thread id, so a conversation's turns group together.

Off unless LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set (plus LANGFUSE_BASE_URL for
a local instance); then every call here is a cheap no-op and the app runs as before.
"""

import os
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from langfuse import Langfuse

_TRACE_ID = re.compile(r"[0-9a-f]{32}")
Mask = Callable[..., Any]


@dataclass
class RequestTrace:
    """What a request needs: the graph run config, and a way to record the outcome."""

    config: dict[str, Any] = field(default_factory=dict)
    _finish: Callable[[dict[str, Any]], None] | None = None

    def finish(self, output: dict[str, Any]) -> None:
        """Attach the outcome (route, decisions, searches...) to the trace's root span."""
        if self._finish is not None:
            self._finish(output)


class Tracing:
    def __init__(self, client: Langfuse | None, public_key: str | None = None) -> None:
        # Give the client its `mask` when you build it: Langfuse applies it to every input,
        # output and metadata value, including the spans the LangChain handler creates.
        # `public_key` ties the LangChain handler to THIS client (Langfuse keeps one client
        # per key; without it the handler picks a default one, which may not exist).
        self.client = client
        self.public_key = public_key

    @classmethod
    def from_env(cls, mask: Mask | None = None) -> Tracing:
        if not (os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY")):
            return cls(None)
        from langfuse import Langfuse  # imported only when tracing is on

        public_key = os.environ["LANGFUSE_PUBLIC_KEY"]
        # The secret key and LANGFUSE_BASE_URL are read from the environment by the client.
        return cls(Langfuse(public_key=public_key, mask=mask), public_key)

    @property
    def enabled(self) -> bool:
        return self.client is not None

    def trace_id_for(self, request_id: str) -> str:
        if _TRACE_ID.fullmatch(request_id) or self.client is None:
            return request_id
        return self.client.create_trace_id(seed=request_id)  # stable for a custom id

    @contextmanager
    def request(
        self,
        *,
        request_id: str,
        session_id: str,
        name: str,
        tags: list[str] | None = None,
    ) -> Iterator[RequestTrace]:
        if self.client is None:
            yield RequestTrace()
            return
        from langfuse import propagate_attributes
        from langfuse.langchain import CallbackHandler

        client = self.client
        with (
            client.start_as_current_observation(
                name=name,
                as_type="agent",
                trace_context={"trace_id": self.trace_id_for(request_id)},
                metadata={"request_id": request_id},
            ) as root,
            propagate_attributes(
                session_id=session_id,
                trace_name=name,
                tags=tags or [name],
                metadata={"request_id": request_id},
            ),
        ):
            config: dict[str, Any] = {
                "callbacks": [
                    CallbackHandler(public_key=self.public_key)
                ],  # every node, LLM call and tool as a span
                "run_name": "graph",  # the root span is `name`; the graph run sits under it
                "metadata": {"request_id": request_id},
            }

            def finish(output: dict[str, Any]) -> None:
                root.update(output=output)

            yield RequestTrace(config, finish)

    def flush(self) -> None:
        if self.client is not None:
            self.client.flush()

    def shutdown(self) -> None:
        if self.client is not None:
            self.client.shutdown()
