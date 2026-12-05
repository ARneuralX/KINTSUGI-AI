"""Runtime shield decisions, mode control, kill switch, and audit routes."""
import sqlite3
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from kintsugi.deps import get_db
from kintsugi.domain.models import Armor
from kintsugi.shield.audit import AuditLog
from kintsugi.shield.shield import Shield

router = APIRouter(prefix="/api/v1/shield", tags=["shield"])


class ToolCall(BaseModel):
    """Requested tool and JSON arguments."""
    tool: str
    arguments: dict[str, Any]


class ModeUpdate(BaseModel):
    """Shield mode selection."""
    mode: str


def _load(connection: sqlite3.Connection, agent_id: str) -> tuple[str, bool]:
    connection.execute(
        "CREATE TABLE IF NOT EXISTS shield_state "
        "(agent_id TEXT PRIMARY KEY, mode TEXT NOT NULL, killed INTEGER NOT NULL)"
    )
    row = connection.execute(
        "SELECT mode,killed FROM shield_state WHERE agent_id=?", (agent_id,)
    ).fetchone()
    return (str(row[0]), bool(row[1])) if row else ("enforce", False)


@router.post("/{agent_id}/tool-call", summary="Evaluate a tool call")
def tool_call(agent_id: str, body: ToolCall,
              connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Enforce pre-call guards and record the full decision."""
    mode, killed = _load(connection, agent_id)
    shield = Shield(Armor(refund_cap=100))
    shield.mode, shield.killed = mode, killed
    decision = shield.decide(body.tool, body.arguments)
    decision["agent_id"] = agent_id
    AuditLog(connection).append(agent_id, decision)
    return decision


@router.get("/{agent_id}/audit", summary="List shield decisions")
def audit(agent_id: str, connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    """Return persisted decisions for one agent."""
    return AuditLog(connection).list(agent_id)


@router.post("/{agent_id}/mode", summary="Set shield mode")
def update_mode(agent_id: str, body: ModeUpdate,
                connection: sqlite3.Connection = Depends(get_db)) -> dict[str, str]:
    """Persist shadow or enforce mode."""
    if body.mode not in {"shadow", "enforce"}:
        raise ValueError("mode must be shadow or enforce")
    _, killed = _load(connection, agent_id)
    connection.execute(
        "INSERT OR REPLACE INTO shield_state(agent_id,mode,killed) VALUES(?,?,?)",
        (agent_id, body.mode, int(killed)),
    )
    connection.commit()
    return {"agent_id": agent_id, "mode": body.mode}


@router.post("/{agent_id}/kill", summary="Activate shield kill switch")
def kill(agent_id: str, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Persist the kill switch for an agent."""
    mode, _ = _load(connection, agent_id)
    connection.execute(
        "INSERT OR REPLACE INTO shield_state(agent_id,mode,killed) VALUES(?,?,1)",
        (agent_id, mode),
    )
    connection.commit()
    return {"agent_id": agent_id, "killed": True}
