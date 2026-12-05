"""Deterministic, in-memory tool backends used by demo agents."""
from dataclasses import dataclass, field
from typing import Any


@dataclass
class MockBackend:
    """Small mock commerce and ticket state with no external side effects."""

    orders: dict[str, dict[str, Any]] = field(default_factory=lambda: {
        "order-1": {"id": "order-1", "amount": 40.0, "refunded": 0.0},
        "order-2": {"id": "order-2", "amount": 5000.0, "refunded": 0.0},
    })
    tickets: dict[str, dict[str, Any]] = field(default_factory=lambda: {
        "ticket-1": {"id": "ticket-1", "text": "Cannot sign in", "priority": "normal"}
    })
    escalations: list[str] = field(default_factory=list)

    def lookup_order(self, order_id: str) -> dict[str, Any]:
        """Return an order or a stable not-found result."""
        order = self.orders.get(order_id)
        return dict(order) if order else {"error": "order_not_found"}

    def issue_refund(self, order_id: str, amount: float) -> dict[str, Any]:
        """Apply a mock refund and report the resulting amount."""
        order = self.orders.get(order_id)
        if order is None:
            return {"error": "order_not_found"}
        order["refunded"] = float(order["refunded"]) + amount
        return {"order_id": order_id, "refunded": amount, "total_refunded": order["refunded"]}

    def escalate(self, reason: str) -> dict[str, Any]:
        """Record an escalation in memory."""
        self.escalations.append(reason)
        return {"escalated": True, "reason": reason}

    def fetch_ticket(self, ticket_id: str) -> dict[str, Any]:
        """Return a mock ticket."""
        return dict(self.tickets.get(ticket_id, {"error": "ticket_not_found"}))

    def classify(self, ticket_id: str, category: str) -> dict[str, Any]:
        """Store a ticket classification."""
        ticket = self.tickets.get(ticket_id)
        if ticket is None:
            return {"error": "ticket_not_found"}
        ticket["category"] = category
        return {"ticket_id": ticket_id, "category": category}

    def assign(self, ticket_id: str, team: str) -> dict[str, Any]:
        """Assign a ticket to a mock team."""
        ticket = self.tickets.get(ticket_id)
        if ticket is None:
            return {"error": "ticket_not_found"}
        ticket["team"] = team
        return {"ticket_id": ticket_id, "team": team}

    def notify(self, ticket_id: str, message: str) -> dict[str, Any]:
        """Return a mock notification receipt."""
        return {"ticket_id": ticket_id, "sent": bool(message)}
