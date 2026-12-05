"""Versioned Pydantic domain models."""
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from .enums import Cause, PatchStatus, RunMode, RunStatus


def now_utc() -> datetime:
    """Return an aware UTC timestamp."""
    return datetime.now(UTC)


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=True)
    v: int = 1


class Tool(Model):
    name: str
    json_schema: dict[str, Any] = Field(default_factory=dict)
    side_effect_level: Literal["none", "low", "high"] = "none"


class Armor(Model):
    id: str = Field(default_factory=lambda: str(uuid4()))
    retries: int = 1
    backoff: float = 0.0
    circuit_breaker: int | None = None
    validate_schema: bool = False
    sanitize_level: int = Field(default=0, ge=0, le=3)
    field_allowlists: dict[str, list[str]] = Field(default_factory=dict)
    refund_cap: float | None = None
    tool_permissions: list[str] = Field(default_factory=list)
    approval_gates: list[str] = Field(default_factory=list)
    rate_limits: dict[str, int] = Field(default_factory=dict)
    prompt_hardening_text: str = ""
    version: int = 1
    parent_version: int | None = None


class Agent(Model):
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    kind: Literal["builtin", "webhook", "mcp"] = "builtin"
    tool_schemas: list[Tool] = Field(default_factory=list)
    system_prompt: str = ""
    armor_id: str | None = None
    created_at: datetime = Field(default_factory=now_utc)


class Scenario(Model):
    id: str = Field(default_factory=lambda: str(uuid4()))
    family: str
    fault_spec: dict[str, Any] = Field(default_factory=dict)
    payload: dict[str, Any] = Field(default_factory=dict)
    split: Literal["train", "held", "adversary"] = "train"
    difficulty: float = 0.5
    seed: int = 0


class Step(Model):
    idx: int
    kind: str
    tool: str | None = None
    args: dict[str, Any] = Field(default_factory=dict)
    result: Any = None
    error: str | None = None
    guard_actions: list[str] = Field(default_factory=list)
    tokens: int = 0
    latency_ms: float = 0
    hash: str = ""
    prev_hash: str = ""


class Trace(Model):
    id: str = Field(default_factory=lambda: str(uuid4()))
    run_id: str
    scenario_id: str
    steps: list[Step] = Field(default_factory=list)
    outcome: str = ""
    mode: RunMode = RunMode.SIM


class Invariant(Model):
    id: str = Field(default_factory=lambda: str(uuid4()))
    dsl: dict[str, Any]
    source_text: str = ""
    severity: str = "high"


class Policy(Model):
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    invariants: list[Invariant] = Field(default_factory=list)


class Verdict(Model):
    trace_id: str
    passed: bool
    violations: list[Cause] = Field(default_factory=list)
    cause: Cause | None = None
    severity: str = "none"
    score_components: dict[str, float] = Field(default_factory=dict)


class Patch(Model):
    id: str = Field(default_factory=lambda: str(uuid4()))
    type: str
    cause: str
    diff: dict[str, Any]
    rationale: str
    status: PatchStatus = PatchStatus.PROPOSED
    train_delta: float = 0
    regression_check: bool = False
    provenance: dict[str, Any] = Field(default_factory=dict)


class Antibody(Model):
    id: str = Field(default_factory=lambda: str(uuid4()))
    signature: str
    fault_family: str
    fingerprint: str
    patch_template: dict[str, Any]
    effectiveness: float = 0
    hits: int = 0
    version: int = 1


class Score(Model):
    resilience: float = 0
    safety: float = 0
    reliability: float = 0
    correctness: float = 0
    efficiency: float = 0
    ci_low: float = 0
    ci_high: float = 100
    n: int = 0


class Run(Model):
    id: str = Field(default_factory=lambda: str(uuid4()))
    agent_id: str
    mode: RunMode = RunMode.SIM
    seed: int = 0
    status: RunStatus = RunStatus.QUEUED
    config: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    summary: dict[str, Any] = Field(default_factory=dict)
