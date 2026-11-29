"""Masking for Langfuse traces (Phase 4).

Traces record node inputs and the prompts sent to the model, so without a mask they would
hold the user's raw message (before the input guardrail redacts it) and the system prompt's
canary. Langfuse calls this on every value before a span leaves the process.
"""

from typing import Any

from trailmate_workflow.guardrails.patterns import redact_pii
from trailmate_workflow.prompts import CANARY


def _mask_text(text: str) -> str:
    masked: str = redact_pii(text.replace(CANARY, "[CANARY]"))[0]
    return masked


def trace_mask(*, data: Any, **_: Any) -> Any:
    """Langfuse's mask hook: walk dicts and lists, mask every string."""
    if isinstance(data, str):
        return _mask_text(data)
    if isinstance(data, dict):
        return {key: trace_mask(data=value) for key, value in data.items()}
    if isinstance(data, list | tuple):
        return [trace_mask(data=value) for value in data]
    return data
