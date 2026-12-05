"""Agent, policy, scenario, and trace endpoints."""
import json
import sqlite3
from typing import Any, cast

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from kintsugi.chaos.forge import forge
from kintsugi.deps import get_db
from kintsugi.domain.errors import NotFoundError
from kintsugi.domain.models import Agent, Policy
from kintsugi.policy.compiler import compile_policy, dry_run
from kintsugi.policy.discovery import discover
from kintsugi.recorder.recorder import Recorder

router = APIRouter(prefix="/api/v1", tags=["agents-policies-scenarios-traces"])


class PolicyText(BaseModel):
    """Natural-language policy compile request."""
    text: str = Field(min_length=1, max_length=4000)


class ForgeRequest(BaseModel):
    """Scenario forge controls."""
    agent_id: str
    n: int = Field(default=10, ge=1, le=100)
    seed: int = 0


class AgentReference(BaseModel):
    """Agent identifier request."""
    agent_id: str


def _agent(connection: sqlite3.Connection, agent_id: str) -> Agent:
    row = connection.execute("SELECT data FROM agents WHERE id=?", (agent_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"agent {agent_id} was not found")
    return Agent.model_validate_json(row[0])


@router.get("/agents", summary="List agents")
def list_agents(connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    """Return registered agents."""
    rows = connection.execute("SELECT data FROM agents ORDER BY id").fetchall()
    return [cast(dict[str, Any], json.loads(row[0])) for row in rows]


@router.post("/agents", summary="Register an agent")
def register_agent(
    agent: Agent, connection: sqlite3.Connection = Depends(get_db)
) -> dict[str, Any]:
    """Register a typed built-in, webhook, or MCP descriptor."""
    connection.execute(
        "INSERT OR REPLACE INTO agents(id,data) VALUES(?,?)", (agent.id, agent.model_dump_json())
    )
    connection.commit()
    return agent.model_dump(mode="json")


@router.get("/agents/{agent_id}", summary="Get an agent")
def get_agent(agent_id: str, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Return one registered agent."""
    return _agent(connection, agent_id).model_dump(mode="json")


@router.get("/scenarios", summary="List scenarios")
def list_scenarios(connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    """Return stored scenarios."""
    rows = connection.execute("SELECT data FROM scenarios ORDER BY id").fetchall()
    return [cast(dict[str, Any], json.loads(row[0])) for row in rows]


@router.post("/scenarios/forge", summary="Forge scenarios from tool schemas")
def forge_scenarios(body: ForgeRequest,
                    connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    """Generate and persist schema-aware test scenarios."""
    scenarios = forge(_agent(connection, body.agent_id), body.n, body.seed)
    connection.executemany(
        "INSERT OR REPLACE INTO scenarios(id,data) VALUES(?,?)",
        [(item.id, item.model_dump_json()) for item in scenarios],
    )
    connection.commit()
    return [item.model_dump(mode="json") for item in scenarios]


@router.post("/policies/compile", summary="Compile a natural-language policy")
def compile_text(
    body: PolicyText, connection: sqlite3.Connection = Depends(get_db)
) -> dict[str, Any]:
    """Compile a deterministic rule and dry-run it against saved trace steps."""
    invariant = compile_policy(body.text)
    rows = connection.execute("SELECT data FROM trace_steps ORDER BY trace_id,idx").fetchall()
    traces = [cast(dict[str, Any], json.loads(row[0])) for row in rows]
    return {"invariant": invariant.model_dump(mode="json"), "dry_run": dry_run(invariant, traces)}


@router.get("/policies", summary="List policies")
def list_policies(connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    """Return saved policies."""
    rows = connection.execute("SELECT data FROM policies ORDER BY id").fetchall()
    return [cast(dict[str, Any], json.loads(row[0])) for row in rows]


@router.post("/policies", summary="Create a policy")
def create_policy(policy: Policy,
                  connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Persist a typed policy."""
    connection.execute(
        "INSERT OR REPLACE INTO policies(id,data) VALUES(?,?)",
        (policy.id, policy.model_dump_json()),
    )
    connection.commit()
    return policy.model_dump(mode="json")


@router.post("/policies/discover", summary="Discover policies from tools")
def discover_policies(body: AgentReference,
                      connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    """Suggest invariants from registered tool side-effect levels."""
    return [item.model_dump(mode="json") for item in discover(_agent(connection, body.agent_id))]


@router.get("/runs/{run_id}/traces", summary="List traces for a run")
def list_traces(run_id: str, connection: sqlite3.Connection = Depends(get_db)) -> list[str]:
    """Return trace IDs recorded for a run."""
    rows = connection.execute(
        "SELECT DISTINCT trace_id FROM trace_steps WHERE run_id=? ORDER BY trace_id", (run_id,)
    ).fetchall()
    return [str(row[0]) for row in rows]


@router.get("/runs/{run_id}/traces/{trace_id}", summary="Get a recorded trace")
def get_trace(run_id: str, trace_id: str,
              connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    """Return trace steps after confirming run ownership."""
    recorder = Recorder(connection)
    steps = recorder.steps(trace_id)
    if not steps:
        raise NotFoundError(f"trace {trace_id} was not found")
    owner = connection.execute(
        "SELECT 1 FROM trace_steps WHERE trace_id=? AND run_id=? LIMIT 1", (trace_id, run_id)
    ).fetchone()
    if owner is None:
        raise NotFoundError(f"trace {trace_id} was not found for run {run_id}")
    return steps


@router.get("/runs/{run_id}/traces/{trace_id}/verify", summary="Verify trace hash chain")
def verify_trace(run_id: str, trace_id: str,
                 connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Verify a trace's append-only integrity chain."""
    steps = get_trace(run_id, trace_id, connection)
    return {"trace_id": trace_id, "valid": Recorder(connection).verify(trace_id),
            "steps": len(steps)}
