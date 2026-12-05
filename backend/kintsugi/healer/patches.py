"""Typed, reversible armor patch helpers."""
from typing import Any

from kintsugi.domain.models import Armor, Patch


def propose_cap_patch(armor: Armor, cap: float, cause: str = "over_limit_action") -> Patch:
    """Propose a refund cap as a reversible armor diff."""
    after = armor.model_copy(update={"refund_cap": cap, "version": armor.version + 1,
                                    "parent_version": armor.version})
    return Patch(type="refund_cap", cause=cause,
                 diff={"before": armor.model_dump(mode="json"),
                       "after": after.model_dump(mode="json")},
                 rationale=f"Limit refunds to {cap:g} and escalate larger requests.")


def apply_patch(armor: Armor, patch: Patch) -> Armor:
    """Apply a patch's after snapshot to a fresh Armor model."""
    after = patch.diff.get("after")
    if not isinstance(after, dict):
        raise ValueError("patch is missing an after snapshot")
    return Armor.model_validate(after)


def rollback_patch(patch: Patch) -> Armor:
    """Restore the armor snapshot captured before a patch."""
    before: Any = patch.diff.get("before")
    if not isinstance(before, dict):
        raise ValueError("patch is missing a before snapshot")
    return Armor.model_validate(before)
