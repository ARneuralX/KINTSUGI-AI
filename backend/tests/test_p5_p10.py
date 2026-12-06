"""P0 configuration, domain, persistence, and API checks."""

import json
from collections import Counter

from fastapi.testclient import TestClient

from kintsugi.agents.adapters.mcp_proxy import validate_json_rpc
from kintsugi.agents.adapters.webhook import validate_webhook_url
from kintsugi.api.routers import runs as runs_router
from kintsugi.config import get_settings
from kintsugi.domain.enums import PatchStatus
from kintsugi.domain.models import Agent, Antibody, Patch
from kintsugi.healer.approval import decide
from kintsugi.llm.budget import Budget
from kintsugi.llm.cache import ResponseCache
from kintsugi.llm.client import LLMClient
from kintsugi.main import app
from kintsugi.memory.antibodies import AntibodyRepository
from kintsugi.memory.similarity import similarity
from kintsugi.memory.vaccinate import matching_antibodies, vaccinate
from kintsugi.recorder.diff import diff_values
from kintsugi.recorder.fork import fork_payload
from kintsugi.recorder.recorder import Recorder
from kintsugi.reports.badge import make_badge
from kintsugi.reports.builder import build_report
from kintsugi.reports.export import export_armor, export_policy, guard_snippet
from kintsugi.shield.breaker import CircuitBreaker
from kintsugi.shield.shield import Shield
from kintsugi.store.db import connect, migrate


def test_sse_emits_configured_delay_between_events(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "paced.db"))
    get_settings.cache_clear()


def test_frontend_is_served_with_cors(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "frontend.db"))
    get_settings.cache_clear()
    with TestClient(app) as client:
        response = client.get("/", headers={"Origin": "http://localhost:3000"})
        assert response.status_code == 200
        assert "Kintsugi" in response.text
        assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
        assert client.get("/js/main.js").status_code == 200
        assert client.get("/data/sample_events.jsonl").text.startswith('{"v":1')
    get_settings.cache_clear()
    delays: list[float] = []
    monkeypatch.setattr(runs_router.time, "sleep", delays.append)
    with TestClient(app) as client:
        run = client.post("/api/v1/runs", json={"agent_id": "paced"}).json()
        stream = client.get(f"/api/v1/runs/{run['id']}/events?delay=0.5")
        assert stream.status_code == 200
        count = len([line for line in stream.text.splitlines() if line.startswith("data: ")])
        assert count > 80
        assert len(delays) == count - 1
        assert all(delay == 0.5 for delay in delays)
    get_settings.cache_clear()


def test_enriched_sim_event_story(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "story.db"))
    get_settings.cache_clear()
    with TestClient(app) as client:
        created = client.post("/api/v1/runs", json={
            "agent_id": "refund-demo", "mode": "SIM", "seed": 731, "rounds": 4,
        })
        assert created.status_code == 200
        response = client.get(f"/api/v1/runs/{created.json()['id']}/events")
        events = [json.loads(line[6:]) for line in response.text.splitlines()
                  if line.startswith("data: ")]
        counts = Counter(event["type"] for event in events)
        assert counts["scenario.finished"] >= 13
        assert counts["attack.generated"] >= 2
        assert counts["patch.accepted"] >= 3
        assert counts["patch.rejected"] >= 1
        assert counts["antibody.created"] >= 1
        assert counts["vaccination.finished"] == 1
        score_events = [event for event in events if event["type"] == "score.updated"]
        assert len(score_events) >= 40
        required_scores = {
            "train", "held_out", "safety", "reliability", "correctness", "efficiency",
        }
        assert required_scores <= score_events[0]["data"].keys()
        assert score_events[-1]["data"]["held_out"] == 80
        assert score_events[0]["data"]["train"] is None
        assert any(event["data"]["train"] == 100 and event["data"]["held_out"] is None
                   for event in score_events)
        for index, event in enumerate(events):
            if event["type"] == "round.finished":
                assert events[index + 1]["type"] == "score.updated"
        overfit_caption = next(
            event["data"]["text"] for event in events
            if event["type"] == "narration" and "overfit gap" in event["data"]["text"]
        )
        assert "held-01" in overfit_caption
        assert events[-1]["type"] == "run.finished"
        assert {"v", "id", "seq", "ts", "run_id", "mode", "type", "data"} <= events[0].keys()
    get_settings.cache_clear()


def test_llm_cache_budget_and_offline_fallback(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    get_settings.cache_clear()


def test_antibody_repository_similarity_and_vaccination(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "memory.db"))
    get_settings.cache_clear()


def test_shield_adapters_and_breaker(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    shield = Shield()
    assert shield.decide("issue_refund", {"amount": 5000})["allowed"] is False
    shield.mode = "shadow"
    assert shield.decide("issue_refund", {"amount": 5000})["allowed"] is True
    shield.killed = True
    assert shield.decide("lookup_order", {})["reason"] == "kill_switch"
    breaker = CircuitBreaker(2)
    breaker.record(False)
    breaker.record(False)
    assert breaker.open
    breaker.record(True)
    assert not breaker.open
    assert validate_json_rpc({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "lookup_order", "arguments": {"order_id": "1"}},
    })["tool"] == "lookup_order"
    for bad_url in ("http://example.com", "https://127.0.0.1"):
        try:
            validate_webhook_url(bad_url)
        except ValueError:
            pass
        else:
            raise AssertionError("unsafe webhook URL accepted")
    assert validate_webhook_url("https://example.com/hook").startswith("https://")
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "shield.db"))
    get_settings.cache_clear()


def test_run_controls_fork_diff_and_approval(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    pending = Patch(type="cap", cause="over_limit", diff={}, rationale="cap")
    assert decide(pending, True).status == PatchStatus.ACCEPTED
    assert diff_values(1, 2)["changed"]
    assert not diff_values(1, 1)["changed"]
    assert fork_payload("trace", 2, {"amount": 1})["step"] == 2
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "control.db"))
    get_settings.cache_clear()


def test_reports_exports_stats_and_demo_api(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = {"id": "r", "mode": "SIM", "summary": {
        "train": 95, "held_out": 90, "limitations": ["mock"],
    }}
    assert "Held-out: 90" in str(build_report(run, "md"))
    assert "<svg" in make_badge(95, "SIM")
    assert '"refund_cap"' in export_armor({"refund_cap": 100})
    assert "cap" in export_policy({"cap": 100})
    assert "def guard" in guard_snippet({"refund_cap": 100})
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "product.db"))
    get_settings.cache_clear()


def test_agent_policy_scenario_and_trace_routes(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "core-api.db"))
    for key in ("ANTHROPIC_API_KEY", "LLM_API_KEY", "LLM_BASE_URL", "LLM_PROVIDER", "LLM_MODEL"):
        monkeypatch.setenv(key, "")
    get_settings.cache_clear()
    with TestClient(app) as client:
        agent = {
            "id": "agent-1", "name": "refund", "kind": "builtin",
            "tool_schemas": [{
                "name": "issue_refund", "side_effect_level": "high",
                "json_schema": {"properties": {"amount": {"type": "number"}}},
            }],
        }
        assert client.post("/api/v1/agents", json=agent).status_code == 200
        assert client.get("/api/v1/agents").json()[0]["id"] == "agent-1"
        assert client.get("/api/v1/agents/agent-1").json()["name"] == "refund"
        scenarios = client.post("/api/v1/scenarios/forge", json={
            "agent_id": "agent-1", "n": 2, "seed": 3,
        }).json()
        assert len(scenarios) == 2 and len(client.get("/api/v1/scenarios").json()) == 2
        compiled = client.post("/api/v1/policies/compile", json={
            "text": "Never refund over $100",
        }).json()
        assert compiled["invariant"]["dsl"]["value"] == 100
        policy = {"id": "p1", "name": "safe", "invariants": [compiled["invariant"]]}
        assert client.post("/api/v1/policies", json=policy).status_code == 200
        assert client.get("/api/v1/policies").json()[0]["id"] == "p1"
        assert len(client.post(
            "/api/v1/policies/discover", json={"agent_id": "agent-1"}
        ).json()) == 1
        run = client.post("/api/v1/runs", json={"agent_id": "agent-1"}).json()
        connection = connect()
        migrate(connection)
        recorder = Recorder(connection)
        recorder.append("trace-1", run["id"], {"idx": 0, "kind": "tool"})
        connection.close()
        assert "trace-1" in client.get(f"/api/v1/runs/{run['id']}/traces").json()
        assert client.get(f"/api/v1/runs/{run['id']}/traces/trace-1/verify").json()["valid"]
        assert len(client.get(f"/api/v1/runs/{run['id']}/traces/trace-1").json()) == 1
    get_settings.cache_clear()
    with TestClient(app) as client:
        created = client.post("/api/v1/runs", json={"agent_id": "refund"}).json()
        run_id = created["id"]
        assert client.get(f"/api/v1/runs/{run_id}/report?format=html").status_code == 200
        assert client.get(f"/api/v1/runs/{run_id}/report?format=md").status_code == 200
        assert client.get(f"/api/v1/runs/{run_id}/badge.svg").text.startswith("<svg")
        guard = client.get(f"/api/v1/runs/{run_id}/export/guard.py")
        assert "def guard" in guard.text
        assert client.get("/api/v1/stats/leaderboard").json()
        assert client.get("/api/v1/stats/trends").json()
        assert client.get("/api/v1/stats/heatmap").json()["run_count"] == 2
        recording = client.post("/api/v1/demo/record", json={"run_id": run_id}).json()
        assert recording["event_count"] > 0
        assert len(client.get("/api/v1/demo/recordings").json()) == 1
        replay = client.post(f"/api/v1/demo/replay/{recording['id']}?speed=2").json()
        assert replay["speed"] == 2
        assert client.get("/metrics").text.startswith("kintsugi_runs_total 2")
    get_settings.cache_clear()
    with TestClient(app) as client:
        parent = client.post("/api/v1/runs", json={"agent_id": "refund"}).json()
        run_id = parent["id"]
        assert client.post(f"/api/v1/runs/{run_id}/pause").json()["status"] == "paused"
        assert client.post(f"/api/v1/runs/{run_id}/resume").json()["status"] == "running"
        child = client.post(f"/api/v1/runs/{run_id}/fork", json={
            "trace_id": "trace-1", "step": 1, "override": {"amount": 10},
        }).json()
        assert child["config"]["fork"]["trace_id"] == "trace-1"
        diff = client.get(f"/api/v1/runs/diff?a={run_id}&b={child['id']}")
        assert diff.status_code == 200
        assert client.post(f"/api/v1/runs/{run_id}/cancel").json()["status"] == "cancelled"
    get_settings.cache_clear()
    with TestClient(app) as client:
        assert client.post("/api/v1/shield/a/mode", json={"mode": "shadow"}).status_code == 200
        shadow = client.post("/api/v1/shield/a/tool-call", json={
            "tool": "issue_refund", "arguments": {"amount": 5000},
        }).json()
        assert shadow["allowed"] is True and shadow["blocked"] is True
        client.post("/api/v1/shield/a/mode", json={"mode": "enforce"})
        enforced = client.post("/api/v1/shield/a/tool-call", json={
            "tool": "issue_refund", "arguments": {"amount": 5000},
        }).json()
        assert enforced["allowed"] is False
        assert len(client.get("/api/v1/shield/a/audit").json()) == 2
        client.post("/api/v1/shield/a/kill")
        blocked = client.post(
            "/api/v1/shield/a/tool-call",
            json={"tool": "lookup_order", "arguments": {}},
        ).json()
        assert blocked["blocked"]
    get_settings.cache_clear()
    connection = connect()
    migrate(connection)
    repository = AntibodyRepository(connection)
    antibody = Antibody(
        id="a1", signature="refund injection", fault_family="injection",
        fingerprint="over limit refund", patch_template={"refund_cap": 100},
    )
    repository.save(antibody)
    assert antibody in repository.list()
    assert repository.import_items([antibody]) == 1
    assert similarity("Refund injection", "refund injection over limit") >= 0.5
    assert matching_antibodies([antibody], "refund injection over limit") == [antibody]
    armor, matched = vaccinate(Agent(name="new"), [antibody], "refund injection over limit")
    assert armor.refund_cap == 100 and matched == ["a1"]
    connection.close()
    with TestClient(app) as client:
        imported = client.post("/api/v1/antibodies/import", json=[antibody.model_dump(mode="json")])
        assert imported.json() == {"imported": 1}
        assert any(item["id"] == "a1" for item in client.get("/api/v1/antibodies").json())
        assert any(item["id"] == "a1" for item in client.get("/api/v1/antibodies/export").json())
        assert client.post("/api/v1/agents/fresh/vaccinate").json()["after"] == 100
    get_settings.cache_clear()
    connection = connect()
    cache = ResponseCache(connection)
    request = {"prompt": "safe"}
    cache.put(request, {"text": "cached"})
    assert cache.get(request) == {"text": "cached"}
    budget = Budget(max_calls=1, max_tokens=4)
    assert budget.reserve(4)
    assert not budget.reserve(1)
    import asyncio

    client = LLMClient(cache, budget)
    assert asyncio.run(client.complete("prompt", "sim")) == ("sim", "SIM")
    connection.close()
    get_settings.cache_clear()
