"""Optional Anthropic client with deterministic SIM fallback."""
import importlib
from typing import Any

from kintsugi.config import get_settings
from kintsugi.llm.budget import Budget
from kintsugi.llm.cache import ResponseCache


class LLMClient:
    """Call Anthropic only when configured; fall back safely on failures."""

    def __init__(self, cache: ResponseCache, budget: Budget | None = None) -> None:
        self.cache = cache
        self.budget = budget or Budget()
        self.fallbacks = 0

    async def complete(self, prompt: str, sim_response: str) -> tuple[str, str]:
        """Return text and actual mode, using SIM on absent key, cache, or errors."""
        settings = get_settings()
        if not settings.anthropic_api_key:
            return sim_response, "SIM"
        request = {"model": "claude-3-5-haiku-latest", "max_tokens": 512, "prompt": prompt}
        cached = self.cache.get(request)
        if cached is not None:
            return str(cached["text"]), "LLM"
        if not self.budget.reserve(max(1, len(prompt) // 4)):
            self.fallbacks += 1
            return sim_response, "SIM"
        try:
            sdk: Any = importlib.import_module("anthropic")
            client: Any = sdk.AsyncAnthropic(api_key=settings.anthropic_api_key)
            response: Any = await client.messages.create(
                model=request["model"],
                max_tokens=request["max_tokens"],
                messages=[{"role": "user", "content": prompt}],
            )
            text = str(response.content[0].text)
            self.cache.put(request, {"text": text})
            return text, "LLM"
        except Exception:
            self.fallbacks += 1
            return sim_response, "SIM"
