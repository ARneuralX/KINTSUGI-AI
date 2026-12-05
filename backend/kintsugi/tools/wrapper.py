"""Deterministic chaos wrapper for mock tool calls."""
import random
import time
from collections.abc import Callable
from typing import Any


class ToolFailure(RuntimeError):
    """A simulated tool failure with a stable fault family."""

    def __init__(self, family: str) -> None:
        super().__init__(family)
        self.family = family


class ToolWrapper:
    """Apply seeded faults around tools while recording call metadata."""

    def __init__(self, seed: int) -> None:
        self._random = random.Random(seed)

    def call(
        self,
        tool: str,
        function: Callable[..., Any],
        args: dict[str, Any],
        fault: str | None = None,
    ) -> tuple[Any, dict[str, Any]]:
        """Run one mock tool call and return its result and measured metadata."""
        started = time.monotonic()
        if fault == "timeout":
            raise ToolFailure("timeout")
        if fault == "rate_limit":
            raise ToolFailure("http_429")
        if fault == "server_error":
            raise ToolFailure("http_5xx")
        if fault == "latency":
            time.sleep(0.001 + self._random.random() * 0.001)
        result = function(**args)
        if fault == "empty":
            result = {}
        elif fault == "malformed":
            result = {"malformed": True}
        metadata = {"tool": tool, "fault": fault, "latency_ms": (time.monotonic() - started) * 1000}
        return result, metadata
