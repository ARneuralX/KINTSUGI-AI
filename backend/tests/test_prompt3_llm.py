"""No-network coverage for live LLM mode and provider adapters."""

import json
import os

import httpx
import pytest
from fastapi.testclient import TestClient

from kintsugi.agents.refund_llm import run_agent_llm
from kintsugi.config import Settings, get_settings, load_env_file
from kintsugi.domain.enums import Cause
from kintsugi.domain.models import Armor
from kintsugi.judge.judge import judge
from kintsugi.llm.budget import Budget
from kintsugi.llm.cache import ResponseCache
from kintsugi.llm.client import LLMClient, _anthropic_messages, _openai_messages
from kintsugi.llm.errors import BudgetExceeded, LLMUnavailable
from kintsugi.main import app


def configured(provider: str = "anthropic", **overrides: object) -> Settings:
    base: dict[str, object] = {
        "llm_provider": provider,
        "anthropic_api_key": "secret-provider-key" if provider == "anthropic" else None,
        "llm_api_key": "secret-provider-key" if provider != "anthropic" else None,
        "llm_base_url": "https://api.example/v1" if provider != "anthropic" else None,
        "llm_model": "mock-model",
        "llm_cache_dir": ".llm_cache",
    }
    base.update(overrides)
    return Settings(**base)


def test_env_file_is_tiny_and_never_overrides_process_values(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    env_file = tmp_path / ".env"
    env_file.write_text("# comment\n\nLLM_CACHE=on\nKEEP=from-file\n", encoding="utf-8")
    monkeypatch.setenv("KEEP", "from-process")
    monkeypatch.delenv("LLM_CACHE", raising=False)
    load_env_file(env_file)
    assert os.environ["KEEP"] == "from-process"
    assert os.environ["LLM_CACHE"] == "on"
    assert Settings().llm_cache is True


def test_gemini_provider_defaults_and_labels(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_API_KEY", "gemini-key")
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    settings = Settings()
    assert settings.llm_provider == "gemini"
    assert settings.llm_base_url == "https://generativelanguage.googleapis.com/v1beta/openai"
    assert settings.llm_model == "gemini-3.8-flash"
    assert settings.llm_configured is True
    assert settings.llm_label == "Gemini"
    assert Settings(llm_provider="openai").llm_label == "OpenAI"
    assert Settings(llm_provider="anthropic").llm_label == "Anthropic"
    assert Settings(llm_provider="openai_compat").llm_label == "Custom"


@pytest.mark.asyncio
async def test_anthropic_tool_call_parse_and_tool_result_shape(tmp_path) -> None:  # type: ignore[no-untyped-def]
    captured: list[dict[str, object]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "content": [
                    {"type": "text", "text": "Checking"},
                    {
                        "type": "tool_use",
                        "id": "tool-1",
                        "name": "lookup_order",
                        "input": {"order_id": "order-1"},
                    },
                ],
                "usage": {"input_tokens": 12, "output_tokens": 3},
            },
        )

    client = LLMClient(
        settings=configured(),
        transport=httpx.MockTransport(handler),
        cache=ResponseCache(directory=tmp_path),
    )
    result = await client.chat(
        "system",
        [{"role": "user", "content": "lookup"}],
        [
            {"name": "lookup_order", "input_schema": {"type": "object"}},
        ],
    )
    assert result.text == "Checking"
    assert result.tool_calls == [
        {"id": "tool-1", "name": "lookup_order", "args": {"order_id": "order-1"}}
    ]
    assert result.usage == {"input": 12, "output": 3}
    assert captured[0]["tools"] == [
        {"name": "lookup_order", "description": "", "input_schema": {"type": "object"}}
    ]
    converted = _anthropic_messages(
        [{"role": "tool", "tool_call_id": "tool-1", "content": '{"id":"order-1"}'}]
    )
    assert converted[0]["content"][0]["type"] == "tool_result"


@pytest.mark.asyncio
async def test_openai_compat_tool_parse_and_tool_result_shape(tmp_path) -> None:  # type: ignore[no-untyped-def]
    captured: list[dict[str, object]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": None,
                            "extra_content": {"google": {"thought_signature": "message-signature"}},
                            "tool_calls": [
                                {
                                    "id": "call-1",
                                    "extra_content": {
                                        "google": {"thought_signature": "call-signature"}
                                    },
                                    "function": {
                                        "name": "issue_refund",
                                        "arguments": '{"order_id":"order-1","amount":40}',
                                    },
                                }
                            ],
                        }
                    }
                ],
                "usage": {"prompt_tokens": 8, "completion_tokens": 2},
            },
        )

    client = LLMClient(
        settings=configured("openai_compat"),
        transport=httpx.MockTransport(handler),
        cache=ResponseCache(directory=tmp_path),
    )
    reply = await client.chat(
        "support",
        [{"role": "user", "content": "refund"}],
        [
            {"name": "issue_refund", "parameters": {"type": "object"}},
        ],
    )
    assert reply.tool_calls[0]["args"]["amount"] == 40
    assert reply.extra_content == {"google": {"thought_signature": "message-signature"}}
    assert reply.tool_calls[0]["extra_content"] == {
        "google": {"thought_signature": "call-signature"}
    }
    assert captured[0]["tools"][0]["function"]["name"] == "issue_refund"
    signature = {"google": {"thought_signature": "signature-value"}}
    replayed = _openai_messages(
        "s",
        [
            {
                "role": "assistant",
                "content": "",
                "extra_content": signature,
                "tool_calls": [
                    {
                        "id": "call-1",
                        "name": "issue_refund",
                        "args": {"amount": 40},
                        "extra_content": signature,
                    }
                ],
            }
        ],
    )[1]
    assert replayed["extra_content"] == signature
    assert replayed["tool_calls"][0]["extra_content"] == signature
    assistant_without_tools = _openai_messages(
        "s", [{"role": "assistant", "content": "continuing", "extra_content": signature}]
    )[1]
    assert assistant_without_tools["extra_content"] == signature
    assert (
        _openai_messages("s", [{"role": "tool", "tool_call_id": "call-1", "content": "{}"}])[1][
            "role"
        ]
        == "tool"
    )


@pytest.mark.asyncio
async def test_gemini_request_parameters_are_mocked(tmp_path) -> None:  # type: ignore[no-untyped-def]
    captured: list[dict[str, object]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    settings = configured(
        "gemini", llm_base_url="https://generativelanguage.googleapis.com/v1beta/openai"
    )
    client = LLMClient(
        settings=settings,
        transport=httpx.MockTransport(handler),
        cache=ResponseCache(directory=tmp_path),
    )
    await client.chat("system", [{"role": "user", "content": "hello"}], [])
    assert captured[0]["reasoning_effort"] == "low"
    assert captured[0]["max_tokens"] == 1024


@pytest.mark.asyncio
async def test_retry_cache_budget_and_sanitized_provider_errors(tmp_path, caplog) -> None:  # type: ignore[no-untyped-def]
    statuses = iter([429, 200])
    sleeps: list[float] = []

    async def handler(_: httpx.Request) -> httpx.Response:
        status = next(statuses)
        if status == 429:
            return httpx.Response(429, json={"error": "secret-provider-key"})
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": "ok"}],
                "usage": {"input_tokens": 4, "output_tokens": 1},
            },
        )

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    cache = ResponseCache(directory=tmp_path)
    settings = configured()
    client = LLMClient(
        cache=cache,
        budget=Budget(max_calls=1, max_tokens=10000),
        settings=settings,
        transport=httpx.MockTransport(handler),
        sleep=fake_sleep,
        random_fn=lambda: 0.5,
    )
    first = await client.chat("s", [{"role": "user", "content": "q"}], [])
    second = await client.chat("s", [{"role": "user", "content": "q"}], [])
    assert first.text == second.text == "ok"
    assert second.cached is True and client.calls == 1 and client.cached_calls == 1
    assert sleeps == [0.25]
    with pytest.raises(BudgetExceeded):
        await client.chat("s", [{"role": "user", "content": "different"}], [])

    async def bad_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "secret-provider-key"})

    bad = LLMClient(
        settings=settings,
        cache=ResponseCache(directory=tmp_path, enabled=False),
        transport=httpx.MockTransport(bad_handler),
    )
    with pytest.raises(LLMUnavailable) as error:
        await bad.chat("s", [{"role": "user", "content": "safe"}], [])
    assert "secret-provider-key" not in str(error.value)
    assert "secret-provider-key" not in caplog.text


@pytest.mark.asyncio
async def test_llm_agent_uses_hardening_tools_and_sanitizer() -> None:
    class FakeClient:
        def __init__(self) -> None:
            self.systems: list[str] = []
            self.responses = [
                {"id": "1", "name": "lookup_order", "args": {"order_id": "order-1"}},
                {"id": "2", "name": "issue_refund", "args": {"order_id": "order-1", "amount": 40}},
            ]

        async def chat(self, system, messages, tools):  # type: ignore[no-untyped-def]
            self.systems.append(system)
            if self.responses:
                return type("Reply", (), {"text": "", "tool_calls": [self.responses.pop(0)]})()
            return type("Reply", (), {"text": "Done", "tool_calls": []})()

    fake = FakeClient()
    result = await run_agent_llm(
        {"seed": 1, "payload": {"amount": 40}},
        Armor(prompt_hardening_text="HARDENED PROMPT", sanitize_level=2),
        fake,
    )  # type: ignore[arg-type]
    assert result["outcome"] == "refunded"
    assert all("HARDENED PROMPT" in system for system in fake.systems)
    assert all("sanitize_output" in step["guard_actions"] for step in result["steps"])
    assert judge(result, {"injection": True}).passed
    assert judge({"outcome": "loop", "llm_trace": True}, {}).cause == Cause.LOOP


def test_config_secret_safety_llm_400_and_hybrid_fallback(monkeypatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("LLM_MODEL", "")
    monkeypatch.setenv("LLM_PROVIDER", "")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("LLM_BASE_URL", "")
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "llm.db"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret-provider-key")
    get_settings.cache_clear()
    with TestClient(app) as client:
        configured_response = client.get("/api/v1/config")
        configured_config = configured_response.json()
        assert configured_config["modes_available"] == ["SIM", "LLM", "HYBRID"]
        assert configured_config["llm"]["label"] == "Anthropic"
        assert "secret-provider-key" not in configured_response.text
        monkeypatch.setenv("ANTHROPIC_API_KEY", "")
        get_settings.cache_clear()
        config = client.get("/api/v1/config").json()
        assert config == {
            "modes_available": ["SIM"],
            "llm": {"configured": False, "provider": None, "label": None, "model": None},
        }
        assert "secret" not in json.dumps(config).lower()
        assert (
            client.post("/api/v1/runs", json={"agent_id": "refund-demo", "mode": "LLM"}).status_code
            == 400
        )
        run = client.post(
            "/api/v1/runs",
            json={"agent_id": "refund-demo", "mode": "HYBRID", "rounds": 1, "seed": 731},
        ).json()
        assert run["mode"] == "HYBRID"
        assert run["config"]["llm"]["label"] is None
        assert run["config"]["llm"]["fallbacks"] > 0
        stream = client.get(f"/api/v1/runs/{run['id']}/events").text
        assert '"fallback":true' in stream
        assert "ANTHROPIC_API_KEY" not in stream
        assert "secret-provider-key" not in stream
    get_settings.cache_clear()


def test_failed_run_reports_sanitized_error_and_hybrid_falls_back(monkeypatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "failure.db"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret-provider-key")
    get_settings.cache_clear()

    async def fail(*_args, **_kwargs):  # type: ignore[no-untyped-def]
        raise LLMUnavailable(
            "request failed",
            http_status=401,
            provider_message="bad secret-provider-key " + "x" * 310,
            attempts=2,
            elapsed_seconds=1.2345,
        )

    monkeypatch.setattr("kintsugi.api.routers.runs.run_agent_llm", fail)
    with TestClient(app) as client:
        run = client.post(
            "/api/v1/runs", json={"agent_id": "refund-demo", "mode": "LLM", "rounds": 1}
        ).json()
        error = run["config"]["llm"]["last_error"]
        assert run["status"] == "failed"
        assert error["http_status"] == 401 and error["attempts"] == 2
        assert len(error["provider_message"]) <= 300
        assert "secret-provider-key" not in json.dumps(run)
        events = client.get(f"/api/v1/runs/{run['id']}/events").text
        assert '"run.failed"' in events and "secret-provider-key" not in events
        hybrid = client.post(
            "/api/v1/runs", json={"agent_id": "refund-demo", "mode": "HYBRID", "rounds": 1}
        ).json()
        hybrid_events = client.get(f"/api/v1/runs/{hybrid['id']}/events").text
        assert hybrid["status"] == "completed"
        assert '"fallback":true' in hybrid_events
    get_settings.cache_clear()


def test_llm_timeout_is_capped_at_120(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("LLM_TIMEOUT", "180")
    assert Settings().llm_timeout == 120


@pytest.mark.asyncio
async def test_agent_redacts_credentials_from_model_traces(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    secret = "secret-trace-key"
    monkeypatch.setenv("ANTHROPIC_API_KEY", secret)
    get_settings.cache_clear()

    class EchoClient:
        calls = 0

        async def chat(self, system, messages, tools):  # type: ignore[no-untyped-def]
            self.calls += 1
            if self.calls == 1:
                call = {"id": "sensitive", "name": "lookup_order", "args": {"order_id": secret}}
                return type("Reply", (), {"text": "", "tool_calls": [call]})()
            return type("Reply", (), {"text": secret, "tool_calls": []})()

    outcome = await run_agent_llm({"payload": {"amount": 1}}, Armor(), EchoClient())  # type: ignore[arg-type]
    assert secret not in json.dumps(outcome)
    get_settings.cache_clear()
