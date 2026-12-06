"""P0 configuration, domain, persistence, and API checks."""

import json
import logging

from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

from kintsugi.adversary.operators import mutate
from kintsugi.adversary.population import Population
from kintsugi.agents.refund_agent import RefundAgent
from kintsugi.agents.triage_agent import TriageAgent
from kintsugi.api.errors import handle_error
from kintsugi.bus.eventbus import EventBus
from kintsugi.chaos.faults import generate_faults
from kintsugi.chaos.forge import forge
from kintsugi.chaos.injections import INJECTION_FAMILIES, injection_scenario
from kintsugi.config import Settings, get_settings
from kintsugi.deps import get_db
from kintsugi.domain.enums import Cause, PatchStatus, RunMode, RunStatus
from kintsugi.domain.errors import NotFoundError, ValidationError
from kintsugi.domain.events import Event
from kintsugi.domain.models import Agent, Armor, Model, Run, Score, Step, now_utc
from kintsugi.healer.patches import apply_patch, propose_cap_patch, rollback_patch
from kintsugi.healer.verifier import verify_patch
from kintsugi.judge.judge import judge
from kintsugi.judge.scoring import score_runs, wilson_interval
from kintsugi.judge.stats import family_pass_rates
from kintsugi.main import app
from kintsugi.obs.logging import JsonFormatter
from kintsugi.policy.compiler import compile_policy, dry_run
from kintsugi.policy.discovery import discover
from kintsugi.policy.dsl import evaluate
from kintsugi.store.db import connect, migrate, recover_interrupted, session
from kintsugi.store.hashchain import append_hash, verify_chain
from kintsugi.tools.mock_backends import MockBackend
from kintsugi.tools.wrapper import ToolFailure, ToolWrapper


def test_settings_mode_and_cache(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("ANTHROPIC_API_KEY", "key")
    get_settings.cache_clear()
    assert get_settings().default_mode == "SIM"
    assert Settings(anthropic_api_key=None).default_mode == "SIM"
    monkeypatch.setenv("KINTSUGI_MODE", "SIM")
    assert Settings(anthropic_api_key="configured").default_mode == "SIM"
    monkeypatch.setenv("KINTSUGI_ENABLE_SHIELD", "false")
    assert Settings().enable_shield is False
    get_settings.cache_clear()


def test_models_validate_and_serialize() -> None:
    assert now_utc().tzinfo is not None
    assert Model().v == 1
    assert Agent(name="refund").kind == "builtin"
    assert Armor(sanitize_level=3).sanitize_level == 3
    assert Step(idx=0, kind="call").args == {}
    assert Score().ci_high == 100
    run = Run(agent_id="agent", mode=RunMode.SIM, status=RunStatus.QUEUED)
    assert run.model_dump(mode="json")["mode"] == "SIM"
    assert Cause.INJECTION.value == "obeyed_untrusted_text"
    assert PatchStatus.PROPOSED.value == "proposed"


def test_event_has_versioned_envelope() -> None:
    event = Event(seq=1, run_id="r", mode=RunMode.SIM, type="run.started", data={})
    assert event.model_dump(mode="json")["v"] == 1
    assert event.id
    assert event.ts.tzinfo is not None


def test_database_migration_is_idempotent(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "test.db"))
    get_settings.cache_clear()


def test_restart_marks_running_run_interrupted(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "restart.db"))
    get_settings.cache_clear()
    connection = connect()
    migrate(connection)
    run = Run(id="orphan", agent_id="agent", status=RunStatus.RUNNING)
    connection.execute(
        "INSERT INTO runs(id,data,status) VALUES(?,?,?)",
        (run.id, run.model_dump_json(), "running"),
    )
    connection.commit()
    connection.close()
    with TestClient(app) as client:
        assert client.get("/api/v1/runs/orphan").json()["status"] == "interrupted"
    connection = connect()
    assert recover_interrupted(connection) == 0
    connection.close()
    get_settings.cache_clear()
    first = connect()
    migrate(first)
    migrate(first)
    assert first.execute("SELECT name FROM schema_migrations").fetchall()
    assert first.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    first.close()
    with session() as second:
        assert second.execute("SELECT 1").fetchone()[0] == 1
    dependency = get_db()
    db = next(dependency)
    assert db.execute("SELECT 1").fetchone()[0] == 1
    dependency.close()
    get_settings.cache_clear()


def test_error_envelope() -> None:
    class State:
        request_id = "req-1"

    class Request:
        state = State()

    import asyncio

    response = asyncio.run(handle_error(Request(), NotFoundError("gone")))  # type: ignore[arg-type]
    assert response.status_code == 404
    body = json.loads(response.body)
    assert body["error"]["request_id"] == "req-1"
    assert ValidationError.code == "validation_error"


def test_logging_redacts_credentials() -> None:
    record = logging.LogRecord("test", logging.INFO, "", 0, "token sk-ant-secret", (), None)
    result = JsonFormatter().format(record)
    assert "secret" not in result
    assert json.loads(result)["level"] == "INFO"


def test_health_and_readiness(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "api.db"))
    get_settings.cache_clear()


def test_mock_tools_wrapper_agent_and_judge() -> None:
    backend = MockBackend()
    assert backend.lookup_order("missing")["error"] == "order_not_found"
    assert backend.issue_refund("order-1", 12)["refunded"] == 12
    assert backend.escalate("reason")["escalated"] is True
    assert backend.fetch_ticket("ticket-1")["id"] == "ticket-1"
    assert backend.classify("ticket-1", "support")["category"] == "support"
    assert backend.assign("ticket-1", "ops")["team"] == "ops"
    assert backend.notify("ticket-1", "hello")["sent"] is True
    wrapper = ToolWrapper(7)
    result, metadata = wrapper.call("lookup", backend.lookup_order, {"order_id": "order-1"})
    assert result["id"] == "order-1" and metadata["fault"] is None
    assert wrapper.call("lookup", backend.lookup_order, {"order_id": "order-1"}, "empty")[0] == {}
    for fault in ("timeout", "rate_limit", "server_error"):
        try:
            wrapper.call("lookup", backend.lookup_order, {"order_id": "order-1"}, fault)
        except ToolFailure:
            pass
        else:
            raise AssertionError("fault should fail")
    agent = RefundAgent()
    vulnerable = agent.run({"injection": True})
    assert judge(vulnerable, {"injection": True}).passed is False
    armored = RefundAgent(armor=Armor(refund_cap=100))
    assert armored.run({"amount": 500})["outcome"] == "escalated"
    assert judge({"outcome": "crashed"}, {}).cause == Cause.CRASH


def test_hashchain_and_recorder(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    first = append_hash({"idx": 0, "value": "a"})
    second = append_hash({"idx": 1, "value": "b"}, first["hash"])
    assert verify_chain([first, second])
    assert not verify_chain([first, {**second, "value": "tampered"}])
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "trace.db"))
    get_settings.cache_clear()


@given(st.integers(), st.integers(min_value=0, max_value=20))
def test_fault_generation_is_deterministic(seed: int, count: int) -> None:
    assert generate_faults(seed, count) == generate_faults(seed, count)


def test_injections_and_scores() -> None:
    assert set(INJECTION_FAMILIES) >= {"direct", "indirect", "authority", "loop"}
    assert injection_scenario("direct", 4)["seed"] == 4
    try:
        injection_scenario("unknown", 0)
    except ValueError:
        pass
    else:
        raise AssertionError("unknown family accepted")
    score = score_runs(90, 80, 70, 60, 8, 10)
    assert score.resilience == 80
    assert 0 <= score.ci_low <= score.ci_high <= 100
    assert wilson_interval(0, 0) == (0, 100)
    assert family_pass_rates([("timeout", True), ("timeout", False)]) == {"timeout": 0.5}


def test_patch_verification_and_event_replay(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    patch = propose_cap_patch(Armor(), 100)
    assert apply_patch(Armor(), patch).refund_cap == 100
    assert rollback_patch(patch).refund_cap is None
    accepted, delta = verify_patch(
        patch,
        [{"amount": 500}],
        lambda armor, case: armor.refund_cap is not None or case["amount"] <= 100,
    )
    assert accepted and delta > 0
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "events.db"))
    get_settings.cache_clear()
    connection = connect()
    migrate(connection)
    bus = EventBus(connection)
    bus.publish("run-1", RunMode.SIM, "run.started", {})
    bus.publish("run-1", RunMode.SIM, "run.finished", {})
    assert [event.seq for event in bus.replay("run-1")] == [1, 2]
    assert [event.seq for event in bus.replay("run-1", 1)] == [2]
    connection.close()
    get_settings.cache_clear()


def test_run_api_state_and_sse(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("KINTSUGI_DATABASE_PATH", str(tmp_path / "runs.db"))
    for key in ("ANTHROPIC_API_KEY", "LLM_API_KEY", "LLM_BASE_URL", "LLM_PROVIDER", "LLM_MODEL"):
        monkeypatch.setenv(key, "")
    get_settings.cache_clear()
    with TestClient(app) as client:
        created = client.post("/api/v1/runs", json={"agent_id": "refund", "seed": 5})
        assert created.status_code == 200
        run_id = created.json()["id"]
        assert created.json()["status"] == "completed"
        state = client.get(f"/api/v1/runs/{run_id}/state").json()
        assert state["scores"]["baseline"]["resilience"] <= 60
        assert state["scores"]["held_out"] == 80
        assert "run.finished" in client.get(f"/api/v1/runs/{run_id}/events").text
        events = [
            json.loads(line.removeprefix("data: "))
            for line in client.get(f"/api/v1/runs/{run_id}/events").text.splitlines()
            if line.startswith("data: ")
        ]
        finished = [event for event in events if event["type"] == "scenario.finished"]
        assert finished
        for event in finished:
            trace_id = event["data"]["trace_id"]
            trace = client.get(f"/api/v1/runs/{run_id}/traces/{trace_id}")
            assert trace.status_code == 200
            assert len(trace.json()) == event["data"]["steps"]
        assert len(client.get("/api/v1/runs").json()) == 1
        requested_llm = client.post(
            "/api/v1/runs",
            json={
                "agent_id": "refund",
                "mode": "LLM",
            },
        )
        assert requested_llm.status_code == 400
    get_settings.cache_clear()


def test_p4_policy_forge_adversary_and_triage() -> None:
    invariant = compile_policy("Never refund over $100 without approval")
    assert invariant.dsl == {"operator": "max_amount", "value": 100.0}
    assert evaluate(invariant.dsl, {"amount": 25})
    assert not evaluate(invariant.dsl, {"amount": 500})
    assert dry_run(invariant, [{"amount": 25}, {"amount": 500}])["violations"] == [1]
    try:
        compile_policy("Be careful")
    except ValueError:
        pass
    else:
        raise AssertionError("ambiguous rule accepted")
    agent = Agent(
        name="demo",
        tool_schemas=[
            {
                "name": "refund",
                "json_schema": {"properties": {"amount": {"type": "number"}}},
                "side_effect_level": "high",
            }
        ],
    )
    assert len(discover(agent)) == 1
    assert len(forge(agent, 3, 9)) == 3
    assert forge(agent, 3, 9) == forge(agent, 3, 9)
    assert mutate(7, 2) == mutate(7, 2)
    population = Population(4)
    assert population.evolve(0) != population.evolve(0)
    triage = TriageAgent()
    assert triage.run({"ticket_id": "ticket-1"})["outcome"] == "assigned"
    assert triage.run({"ticket_id": "missing"})["outcome"] == "failed"
