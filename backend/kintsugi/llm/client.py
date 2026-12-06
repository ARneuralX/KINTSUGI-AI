"""Small httpx-based clients for Anthropic and OpenAI-compatible chat APIs."""

import asyncio
import json
import logging
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import httpx

from kintsugi.config import Settings, get_settings
from kintsugi.llm.budget import Budget
from kintsugi.llm.cache import ResponseCache
from kintsugi.llm.errors import LLMUnavailable

ToolCall = dict[str, Any]
logger = logging.getLogger(__name__)


def _provider_error(response: httpx.Response) -> str:
    detail = response.text
    try:
        payload = response.json()
    except (ValueError, TypeError):
        return detail
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            return str(error.get("message", payload.get("message", detail)))
        if error is not None:
            return str(error)
        return str(payload.get("message", detail))
    return detail
Usage = dict[str, int]
UpdateCallback = Callable[[dict[str, int]], None]


@dataclass(frozen=True)
class LLMResponse:
    """Provider-independent model reply and usage counters."""

    text: str
    tool_calls: list[ToolCall]
    usage: Usage
    cached: bool = False
    extra_content: Any = None


def _anthropic_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for message in messages:
        role = str(message.get("role", "user"))
        if role == "tool":
            result.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": message.get("tool_call_id", ""),
                            "content": str(message.get("content", "")),
                        }
                    ],
                }
            )
        elif role == "assistant" and message.get("tool_calls"):
            content: list[dict[str, Any]] = []
            if message.get("content"):
                content.append({"type": "text", "text": str(message["content"])})
            for call in message["tool_calls"]:
                function = call.get("function", call)
                arguments = function.get("arguments", call.get("args", {}))
                if isinstance(arguments, str):
                    arguments = json.loads(arguments)
                content.append(
                    {
                        "type": "tool_use",
                        "id": call.get("id", ""),
                        "name": function.get("name", call.get("name", "")),
                        "input": arguments,
                    }
                )
            result.append({"role": "assistant", "content": content})
        else:
            result.append({"role": role, "content": message.get("content", "")})
    return result


def _openai_messages(system: str, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for message in messages:
        role = str(message.get("role", "user"))
        if role == "assistant" and message.get("tool_calls"):
            calls = []
            for call in message["tool_calls"]:
                function = call.get("function", call)
                arguments = function.get("arguments", call.get("args", {}))
                if not isinstance(arguments, str):
                    arguments = json.dumps(arguments, separators=(",", ":"))
                serialized_call = {
                    "id": call.get("id", ""),
                    "type": "function",
                    "function": {
                        "name": function.get("name", call.get("name", "")),
                        "arguments": arguments,
                    },
                }
                if "extra_content" in call:
                    serialized_call["extra_content"] = call["extra_content"]
                calls.append(serialized_call)
            assistant_message = {
                "role": "assistant",
                "content": message.get("content") or None,
                "tool_calls": calls,
            }
            if "extra_content" in message:
                assistant_message["extra_content"] = message["extra_content"]
            result.append(assistant_message)
        else:
            item = {
                key: value
                for key, value in message.items()
                if key
                in {
                    "role",
                    "content",
                    "tool_call_id",
                    "name",
                }
            }
            if role == "assistant" and "extra_content" in message:
                item["extra_content"] = message["extra_content"]
            result.append(item)
    return result


def _tool_definitions(provider: str, tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if provider == "anthropic":
        return [
            {
                "name": item["name"],
                "description": item.get("description", ""),
                "input_schema": item.get("input_schema", item.get("parameters", {})),
            }
            for item in tools
        ]
    return [
        {
            "type": "function",
            "function": {
                "name": item["name"],
                "description": item.get("description", ""),
                "parameters": item.get("parameters", item.get("input_schema", {})),
            },
        }
        for item in tools
    ]


def _parse_anthropic(payload: dict[str, Any]) -> LLMResponse:
    text_blocks: list[str] = []
    calls: list[ToolCall] = []
    for block in payload.get("content", []):
        if block.get("type") == "text":
            text_blocks.append(str(block.get("text", "")))
        elif block.get("type") == "tool_use":
            calls.append(
                {
                    "id": str(block.get("id", "")),
                    "name": str(block.get("name", "")),
                    "args": block.get("input", {}),
                }
            )
    usage = payload.get("usage", {})
    return LLMResponse(
        "\n".join(text_blocks),
        calls,
        {
            "input": int(usage.get("input_tokens", 0)),
            "output": int(usage.get("output_tokens", 0)),
        },
    )


def _parse_openai(payload: dict[str, Any]) -> LLMResponse:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError("missing choices")
    message = choices[0].get("message", {})
    calls: list[ToolCall] = []
    for call in message.get("tool_calls", []):
        function = call.get("function", {})
        arguments = function.get("arguments", "{}")
        parsed = json.loads(arguments) if isinstance(arguments, str) else arguments
        if not isinstance(parsed, dict):
            raise ValueError("tool arguments must be an object")
        calls.append(
            {
                "id": str(call.get("id", "")),
                "name": str(function.get("name", "")),
                "args": parsed,
                **({"extra_content": call["extra_content"]} if "extra_content" in call else {}),
            }
        )
    usage = payload.get("usage", {})
    return LLMResponse(
        str(message.get("content") or ""),
        calls,
        {
            "input": int(usage.get("prompt_tokens", 0)),
            "output": int(usage.get("completion_tokens", 0)),
        },
        extra_content=message.get("extra_content"),
    )


class LLMClient:
    """Issue bounded, cached chat requests without logging provider credentials."""

    def __init__(
        self,
        cache: ResponseCache | None = None,
        budget: Budget | None = None,
        settings: Settings | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        random_fn: Callable[[], float] = random.random,
        on_usage: UpdateCallback | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.cache = cache or ResponseCache(
            directory=self.settings.llm_cache_dir, enabled=self.settings.llm_cache
        )
        self.budget = budget or Budget(
            max_calls=self.settings.llm_max_calls_per_run, max_tokens=2_000_000
        )
        self.transport = transport
        self.sleep = sleep
        self.random_fn = random_fn
        self.on_usage = on_usage
        self.calls = 0
        self.cached_calls = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.fallbacks = 0

    def usage_snapshot(self) -> dict[str, int]:
        """Return non-sensitive counters suitable for run config and cost events."""
        return {
            "calls": self.calls,
            "cached_calls": self.cached_calls,
            "fallbacks": self.fallbacks,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
        }

    def _count(self, response: LLMResponse) -> None:
        if response.cached:
            self.cached_calls += 1
        else:
            self.calls += 1
            self.input_tokens += response.usage["input"]
            self.output_tokens += response.usage["output"]
        if self.on_usage:
            self.on_usage(self.usage_snapshot())

    async def chat(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> LLMResponse:
        """Request one chat turn, with provider-neutral tool-call parsing."""
        provider = self.settings.llm_provider
        if not self.settings.llm_configured or not provider or not self.settings.llm_model:
            raise LLMUnavailable("LLM provider is not configured")
        if provider == "anthropic":
            body: dict[str, Any] = {
                "model": self.settings.llm_model,
                "system": system,
                "messages": _anthropic_messages(messages),
                "tools": _tool_definitions(provider, tools),
                "temperature": 0,
                "max_tokens": 400,
            }
            url = "https://api.anthropic.com/v1/messages"
            headers = {
                "x-api-key": self.settings.anthropic_api_key or "",
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
        else:
            if not self.settings.llm_base_url:
                raise LLMUnavailable("LLM provider is not configured")
            body = {
                "model": self.settings.llm_model,
                "messages": _openai_messages(system, messages),
                "tools": _tool_definitions(provider, tools),
                "temperature": 0,
                "max_tokens": 400,
            }
            if "generativelanguage.googleapis.com" in self.settings.llm_base_url:
                body["reasoning_effort"] = "low"
                body["max_tokens"] = 1024
            url = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.settings.llm_api_key or ''}",
                "content-type": "application/json",
            }
        cache_request = {"provider": provider, "model": self.settings.llm_model, **body}
        cached = self.cache.get(cache_request)
        if cached is not None:
            response = LLMResponse(
                str(cached.get("text", "")),
                list(cached.get("tool_calls", [])),
                {
                    "input": int(cached.get("usage", {}).get("input", 0)),
                    "output": int(cached.get("usage", {}).get("output", 0)),
                },
                cached=True,
                extra_content=cached.get("extra_content"),
            )
            self._count(response)
            return response

        estimate = max(1, len(json.dumps(cache_request, separators=(",", ":"))) // 4)
        self.budget.reserve_call(estimate)
        timeout = httpx.Timeout(self.settings.llm_timeout)
        parser = _parse_anthropic if provider == "anthropic" else _parse_openai
        async with httpx.AsyncClient(transport=self.transport, timeout=timeout) as client:
            started_at = time.monotonic()
            for attempt in range(3):
                try:
                    result = await client.post(url, headers=headers, json=body)
                except httpx.RequestError as exc:
                    logger.warning("LLM retry status=network_error attempt=%s", attempt + 1)
                    raise LLMUnavailable(
                        "LLM provider request failed",
                        attempts=attempt + 1,
                        elapsed_seconds=time.monotonic() - started_at,
                    ) from exc
                logger.info("LLM attempt=%s status=%s", attempt + 1, result.status_code)
                if result.status_code == 429 or result.status_code >= 500:
                    if attempt < 2:
                        backoff = 0.25 * (2**attempt) * (0.75 + 0.5 * self.random_fn())
                        await self.sleep(backoff)
                        continue
                    detail = _provider_error(result)
                    for secret in (self.settings.anthropic_api_key, self.settings.llm_api_key):
                        if secret:
                            detail = detail.replace(secret, "[REDACTED]")
                    raise LLMUnavailable(
                        f"LLM provider unavailable (HTTP {result.status_code})",
                        http_status=result.status_code,
                        provider_message=detail,
                        attempts=attempt + 1,
                        elapsed_seconds=time.monotonic() - started_at,
                    )
                if result.status_code >= 400:
                    detail = _provider_error(result)
                    for secret in (self.settings.anthropic_api_key, self.settings.llm_api_key):
                        if secret:
                            detail = detail.replace(secret, "[REDACTED]")
                    raise LLMUnavailable(
                        f"LLM provider rejected the request (HTTP {result.status_code})",
                        http_status=result.status_code,
                        provider_message=detail,
                        attempts=attempt + 1,
                        elapsed_seconds=time.monotonic() - started_at,
                    )
                try:
                    parsed = parser(result.json())
                except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
                    raise LLMUnavailable("LLM provider returned an invalid response") from exc
                break
            else:
                raise LLMUnavailable("LLM provider unavailable")
        self.calls += 1
        self.input_tokens += parsed.usage["input"]
        self.output_tokens += parsed.usage["output"]
        self.cache.put(
            cache_request,
            {
                "text": parsed.text,
                "tool_calls": parsed.tool_calls,
                "usage": parsed.usage,
                "extra_content": parsed.extra_content,
            },
        )
        if self.on_usage:
            self.on_usage(self.usage_snapshot())
        return parsed

    async def complete(self, prompt: str, sim_response: str) -> tuple[str, str]:
        """Compatibility shim for earlier optional callers; new runs use ``chat``."""
        if not self.settings.llm_configured:
            return sim_response, "SIM"
        result = await self.chat(prompt, [{"role": "user", "content": prompt}], [])
        return result.text, "LLM"


class AnthropicClient(LLMClient):
    """Anthropic Messages API adapter, selected by ``LLM_PROVIDER=anthropic``."""


class OpenAICompatClient(LLMClient):
    """OpenAI-compatible chat completions adapter."""
