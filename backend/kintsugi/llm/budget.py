"""Per-run token and call budget accounting."""

from dataclasses import dataclass

from kintsugi.llm.errors import BudgetExceeded


@dataclass
class Budget:
    """Mutable request budget with an explicit exhaustion check."""

    max_calls: int = 20
    max_tokens: int = 20_000
    calls: int = 0
    tokens: int = 0

    def reserve(self, estimated_tokens: int) -> bool:
        """Reserve a call if both call and token caps allow it."""
        if self.calls + 1 > self.max_calls or self.tokens + estimated_tokens > self.max_tokens:
            return False
        self.calls += 1
        self.tokens += estimated_tokens
        return True

    def reserve_call(self, estimated_tokens: int) -> None:
        """Reserve one provider call or raise the explicit budget exception."""
        if not self.reserve(estimated_tokens):
            raise BudgetExceeded("per-run LLM call budget exceeded")
