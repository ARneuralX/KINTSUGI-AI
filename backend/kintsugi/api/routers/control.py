"""Run lifecycle controls, approvals, forks, diffs, and WebSocket replay."""
import sqlite3
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from kintsugi.bus.eventbus import EventBus
from kintsugi.config import get_settings
from kintsugi.deps import get_db
from kintsugi.domain.enums import RunStatus
from kintsugi.domain.errors import NotFoundError
from kintsugi.domain.models import Run
from kintsugi.healer.approval import decide
from kintsugi.recorder.diff import diff_values
from kintsugi.recorder.fork import fork_payload

router = APIRouter(prefix="/api/v1", tags=["run-control"])


class ForkRequest(BaseModel):
    """Trace fork parameters."""
    trace_id: str
    step: int = Field(ge=0)
    override: dict[str, Any] = Field(default_factory=dict)


def _get(connection: sqlite3.Connection, run_id: str) -> Run:
    row = connection.execute("SELECT data FROM runs WHERE id=?", (run_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"run {run_id} was not found")
    return Run.model_validate_json(row[0])


def _put(connection: sqlite3.Connection, run: Run) -> None:
    connection.execute(
        "INSERT OR REPLACE INTO runs(id,data,status) VALUES(?,?,?)",
        (run.id, run.model_dump_json(), str(run.status)),
    )
    connection.commit()


def _transition(run: Run, status: RunStatus) -> Run:
    run.status = status
    return run


@router.post("/runs/{run_id}/pause", summary="Pause a run")
def pause(run_id: str, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Mark a run paused."""
    run = _transition(_get(connection, run_id), RunStatus.PAUSED)
    _put(connection, run)
    return run.model_dump(mode="json")


@router.post("/runs/{run_id}/resume", summary="Resume a run")
def resume(run_id: str, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Resume a paused run."""
    run = _transition(_get(connection, run_id), RunStatus.RUNNING)
    _put(connection, run)
    return run.model_dump(mode="json")


@router.post("/runs/{run_id}/cancel", summary="Cancel a run")
def cancel(run_id: str, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Mark a run cancelled."""
    run = _transition(_get(connection, run_id), RunStatus.CANCELLED)
    _put(connection, run)
    return run.model_dump(mode="json")


@router.post("/runs/{run_id}/fork", summary="Fork a run at a trace step")
def fork(run_id: str, body: ForkRequest,
         connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Create a queued child run with a recorded fork override."""
    parent = _get(connection, run_id)
    config = dict(parent.config)
    config["fork"] = fork_payload(body.trace_id, body.step, body.override)
    child = Run(id=str(uuid4()), agent_id=parent.agent_id, mode=parent.mode,
                seed=parent.seed, status=RunStatus.QUEUED, config=config)
    _put(connection, child)
    EventBus(connection).publish(child.id, child.mode, "run.started", {"forked_from": run_id})
    return child.model_dump(mode="json")


@router.get("/runs/diff", summary="Compare two runs")
def run_diff(a: str, b: str, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Compare run summary fields."""
    left, right = _get(connection, a), _get(connection, b)
    keys = sorted(set(left.summary) | set(right.summary))
    return {key: diff_values(left.summary.get(key), right.summary.get(key)) for key in keys}


def _patch_decision(run_id: str, patch_id: str, approve: bool,
                    connection: sqlite3.Connection) -> dict[str, Any]:
    run = _get(connection, run_id)
    patches = run.summary.get("patches", [])
    for index, item in enumerate(patches):
        if item.get("id") == patch_id:
            from kintsugi.domain.models import Patch

            updated = decide(Patch.model_validate(item), approve)
            patches[index] = updated.model_dump(mode="json")
            run.summary["patches"] = patches
            _put(connection, run)
            EventBus(connection).publish(run.id, run.mode,
                "patch.accepted" if approve else "patch.rejected", {"patch_id": patch_id})
            return updated.model_dump(mode="json")
    raise NotFoundError(f"patch {patch_id} was not found")


@router.post("/runs/{run_id}/patches/{patch_id}/approve", summary="Approve a patch")
def approve(run_id: str, patch_id: str,
            connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Accept an awaiting patch."""
    return _patch_decision(run_id, patch_id, True, connection)


@router.post("/runs/{run_id}/patches/{patch_id}/reject", summary="Reject a patch")
def reject(run_id: str, patch_id: str,
           connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Reject an awaiting patch."""
    return _patch_decision(run_id, patch_id, False, connection)


@router.websocket("/ws/runs/{run_id}")
async def run_socket(websocket: WebSocket, run_id: str) -> None:
    """Send the persisted event history once, then close cleanly."""
    await websocket.accept()
    connection = sqlite3.connect(get_settings().database_path)
    try:
        events = EventBus(connection).replay(run_id)
        for event in events:
            await websocket.send_text(event.model_dump_json())
    except (sqlite3.Error, WebSocketDisconnect):
        pass
    finally:
        connection.close()
        await websocket.close()
