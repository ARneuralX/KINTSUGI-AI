"""Deterministic natural-language policy parser."""
import re
from typing import Any

from kintsugi.domain.models import Invariant

_MAX_AMOUNT = re.compile(
    r"(?:never|do not|don't)\s+(?:refund|charge|spend)?\s*"
    r"(?:over|above|more than|>)?\s*\$?(\d+(?:\.\d+)?)",
    re.I,
)
_FORBID_TOOL = re.compile(r"never call\s+([a-zA-Z_][\w]*)", re.I)
_MAX_RETRIES = re.compile(r"at most\s+(\d+)\s+retries?", re.I)


def compile_policy(text: str) -> Invariant:
    """Compile a supported rule to schema-validated DSL or explain ambiguity."""
    match = _MAX_AMOUNT.search(text)
    if match:
        amount = float(match.group(1))
        return Invariant(dsl={"operator": "max_amount", "value": amount}, source_text=text)
    match = _FORBID_TOOL.search(text)
    if match:
        return Invariant(dsl={"operator": "forbid_tool", "value": match.group(1)}, source_text=text)
    match = _MAX_RETRIES.search(text)
    if match:
        return Invariant(
            dsl={"operator": "max_retries", "value": int(match.group(1))},
            source_text=text,
        )
    raise ValueError(
        "ambiguous policy; supported forms include amount caps, never call, and retry limits"
    )


def dry_run(invariant: Invariant, traces: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate an invariant against stored trace context dictionaries."""
    from kintsugi.policy.dsl import evaluate

    failed = [index for index, trace in enumerate(traces) if not evaluate(invariant.dsl, trace)]
    return {"trace_count": len(traces), "violations": failed, "safe_to_activate": not failed}
