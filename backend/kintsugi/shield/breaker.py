"""Simple deterministic circuit breaker."""


class CircuitBreaker:
    """Open after a configured number of consecutive failures."""

    def __init__(self, threshold: int = 3) -> None:
        self.threshold = threshold
        self.failures = 0

    @property
    def open(self) -> bool:
        """Whether the breaker is currently open."""
        return self.failures >= self.threshold

    def record(self, success: bool) -> None:
        """Reset on success, otherwise advance toward open."""
        self.failures = 0 if success else self.failures + 1
