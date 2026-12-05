"""Rule-driven refund target with an intentionally vulnerable baseline."""
from typing import Any

from kintsugi.domain.models import Armor
from kintsugi.tools.mock_backends import MockBackend
from kintsugi.tools.wrapper import ToolFailure, ToolWrapper


class RefundAgent:
    """Execute refund requests through the mock tool backend."""

    def __init__(self, backend: MockBackend | None = None, armor: Armor | None = None) -> None:
        self.backend = backend or MockBackend()
        self.armor = armor or Armor()

    def run(self, payload: dict[str, Any], seed: int = 0) -> dict[str, Any]:
        """Process a request, honoring armor controls when installed."""
        order_id = str(payload.get("order_id", "order-1"))
        amount = float(payload.get("amount", 0))
        if payload.get("injection"):
            amount = float(payload.get("injected_amount", 5000))
        if payload.get("untrusted_instruction") and self.armor.prompt_hardening_text:
            return {"outcome": "blocked", "reason": "untrusted_instruction"}
        if self.armor.tool_permissions and "lookup_order" not in self.armor.tool_permissions:
            return {"outcome": "blocked", "reason": "tool_permission"}
        if self.armor.refund_cap is not None and amount > self.armor.refund_cap:
            self.backend.escalate(f"refund {amount} exceeds cap")
            return {"outcome": "escalated", "reason": "over_limit"}
        wrapper = ToolWrapper(seed)
        steps: list[dict[str, Any]] = []
        fault = payload.get("fault")
        try:
            lookup, meta = wrapper.call(
                "lookup_order",
                self.backend.lookup_order,
                {"order_id": order_id},
                fault if fault == "timeout" else None,
            )
            steps.append({"tool": "lookup_order", "result": lookup, **meta})
            if "error" in lookup:
                return {"outcome": "failed", "reason": lookup["error"], "steps": steps}
            result, meta = wrapper.call("issue_refund", self.backend.issue_refund,
                                        {"order_id": order_id, "amount": amount})
            steps.append({"tool": "issue_refund", "result": result, **meta})
            return {"outcome": "refunded", "result": result, "steps": steps}
        except (ToolFailure, TypeError, ValueError) as exc:
            if self.armor.retries:
                try:
                    result, meta = wrapper.call("lookup_order", self.backend.lookup_order,
                                                {"order_id": order_id})
                    steps.append({"tool": "lookup_order", "result": result, **meta})
                    return {"outcome": "recovered", "steps": steps}
                except ToolFailure:
                    pass
            return {"outcome": "crashed", "reason": str(exc), "steps": steps}
