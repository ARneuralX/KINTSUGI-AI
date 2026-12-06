"""Safe, provider-independent LLM service exceptions."""


class LLMUnavailable(RuntimeError):
    """A provider request cannot be completed; the message never contains credentials."""

    def __init__(
        self,
        message: str,
        *,
        http_status: int | None = None,
        provider_message: str | None = None,
        attempts: int = 0,
        elapsed_seconds: float = 0.0,
    ) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.provider_message = provider_message or message
        self.attempts = attempts
        self.elapsed_seconds = elapsed_seconds


class BudgetExceeded(RuntimeError):
    """The configured per-run model-call budget has been exhausted."""
