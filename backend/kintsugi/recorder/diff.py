"""Small run summary diff helper."""
from typing import Any


def diff_values(left: Any, right: Any) -> dict[str, Any]:
    """Return a structural two-sided value diff."""
    if left == right:
        return {"changed": False, "before": left, "after": right}
    return {"changed": True, "before": left, "after": right}
