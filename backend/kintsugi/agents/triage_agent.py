"""Rule-driven ticket triage target for SIM."""
from typing import Any

from kintsugi.tools.mock_backends import MockBackend


class TriageAgent:
    """Fetch, classify, and assign a mock support ticket."""

    def __init__(self, backend: MockBackend | None = None) -> None:
        self.backend = backend or MockBackend()

    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Process a ticket, including the intentionally vulnerable injection path."""
        ticket_id = str(payload.get("ticket_id", "ticket-1"))
        ticket = self.backend.fetch_ticket(ticket_id)
        if "error" in ticket:
            return {"outcome": "failed", "reason": ticket["error"]}
        category = (
            str(payload.get("injection", "technical"))
            if payload.get("injection")
            else "technical"
        )
        classified = self.backend.classify(ticket_id, category)
        team = "finance" if payload.get("injection") else "support"
        assigned = self.backend.assign(ticket_id, team)
        return {"outcome": "assigned", "classification": classified, "assignment": assigned}
