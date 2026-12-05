"""Small validated policy DSL evaluator."""
from typing import Any


def evaluate(invariant: dict[str, Any], context: dict[str, Any]) -> bool:
    """Evaluate supported amount, forbidden-tool, and retry constraints."""
    operator = invariant.get("operator")
    if operator == "max_amount":
        return float(context.get("amount", 0)) <= float(invariant["value"])
    if operator == "forbid_tool":
        return bool(context.get("tool") != invariant["value"])
    if operator == "max_retries":
        return int(context.get("retries", 0)) <= int(invariant["value"])
    raise ValueError(f"unsupported policy operator: {operator}")
