"""Persistable event envelope."""
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from .enums import RunMode


class Event(BaseModel):
    """A versioned event delivered to UI clients."""
    model_config = ConfigDict(use_enum_values=True)
    v: int = 1
    id: str = Field(default_factory=lambda: str(uuid4()))
    seq: int
    ts: datetime = Field(default_factory=lambda: datetime.now(UTC))
    run_id: str
    mode: RunMode
    type: str
    data: dict[str, Any]
