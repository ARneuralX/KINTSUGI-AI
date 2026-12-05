"""Pre-call shield for tool permission and refund amount guards."""
from typing import Any

from kintsugi.domain.models import Armor


class Shield:
    """Evaluate tool calls in shadow or enforce mode with a kill switch."""

    def __init__(self, armor: Armor | None = None) -> None:
        self.armor = armor or Armor(refund_cap=100)
        self.mode = "enforce"
        self.killed = False

    def decide(self, tool: str, args: dict[str, Any]) -> dict[str, Any]:
        """Return allow/block decision and structured reason."""
        reason: str | None = None
        if self.killed:
            reason = "kill_switch"
        elif self.armor.tool_permissions and tool not in self.armor.tool_permissions:
            reason = "tool_permission"
        elif tool == "issue_refund" and self.armor.refund_cap is not None:
            if float(args.get("amount", 0)) > self.armor.refund_cap:
                reason = "refund_cap"
        blocked = reason is not None
        return {"tool": tool, "allowed": not blocked or self.mode == "shadow",
                "blocked": blocked, "mode": self.mode, "reason": reason}
