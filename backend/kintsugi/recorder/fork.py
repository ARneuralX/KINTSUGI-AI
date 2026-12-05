"""Trace fork data preparation."""
from typing import Any


def fork_payload(trace_id: str, step: int, override: dict[str, Any]) -> dict[str, Any]:
    """Describe a deterministic fork point and its explicit override."""
    if step < 0:
        raise ValueError("step must be non-negative")
    return {"trace_id": trace_id, "step": step, "override": override}
