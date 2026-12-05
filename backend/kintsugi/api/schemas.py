"""Request and response models for the REST API."""

from typing import Any

from pydantic import BaseModel, Field

from kintsugi.domain.enums import RunMode


class RunCreate(BaseModel):
    """Create a deterministic simulation run."""

    agent_id: str
    mode: RunMode = RunMode.SIM
    seed: int = 0
    rounds: int | None = Field(default=None, ge=1, le=20)
    flags: dict[str, bool] = Field(default_factory=dict)


class RunSnapshot(BaseModel):
    """Compact persisted run state."""

    run: dict[str, Any]
    scores: dict[str, Any]
    patches: list[dict[str, Any]] = Field(default_factory=list)
    antibodies: list[dict[str, Any]] = Field(default_factory=list)
