"""Safe, provider-independent LLM service exceptions."""


class LLMUnavailable(RuntimeError):
    """A provider request cannot be completed; the message never contains credentials."""


class BudgetExceeded(RuntimeError):
    """The configured per-run model-call budget has been exhausted."""
