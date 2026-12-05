"""Reports, exports, demo recordings, and aggregate statistics."""
import json
import sqlite3
from typing import Any, cast
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from kintsugi.deps import get_db
from kintsugi.domain.errors import NotFoundError
from kintsugi.reports.badge import make_badge
from kintsugi.reports.builder import build_report
from kintsugi.reports.export import export_armor, export_policy, guard_snippet

router = APIRouter(prefix="/api/v1", tags=["reports-stats-demo"])


class RecordRequest(BaseModel):
    """Run identifier for a demo recording."""
    run_id: str


def _run(connection: sqlite3.Connection, run_id: str) -> dict[str, Any]:
    row = connection.execute("SELECT data FROM runs WHERE id=?", (run_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"run {run_id} was not found")
    return cast(dict[str, Any], json.loads(row[0]))


def _armor(run: dict[str, Any]) -> dict[str, Any]:
    patches = run.get("summary", {}).get("patches", [])
    if patches:
        return cast(dict[str, Any], patches[-1].get("diff", {}).get("after", {}))
    return {"refund_cap": None, "tool_permissions": []}


@router.get("/runs/{run_id}/report", summary="Build a run report")
def report(run_id: str, format: str = "json",
           connection: sqlite3.Connection = Depends(get_db)) -> Any:
    """Return JSON, Markdown, or HTML report output."""
    result = build_report(_run(connection, run_id), format)
    if format == "html":
        return Response(str(result), media_type="text/html")
    if format == "md":
        return Response(str(result), media_type="text/markdown")
    if not isinstance(result, dict):
        raise HTTPException(status_code=400, detail="invalid report format")
    return result


@router.get("/runs/{run_id}/badge.svg", summary="Download resilience badge")
def badge(run_id: str, connection: sqlite3.Connection = Depends(get_db)) -> Response:
    """Return a mode-labeled SVG score badge."""
    run = _run(connection, run_id)
    score = float(run.get("summary", {}).get("train", 0))
    return Response(make_badge(score, str(run.get("mode", "SIM"))), media_type="image/svg+xml")


@router.get("/runs/{run_id}/export/armor.json", summary="Export final Armor")
def armor_export(run_id: str, connection: sqlite3.Connection = Depends(get_db)) -> Response:
    """Download the final Armor JSON."""
    return Response(export_armor(_armor(_run(connection, run_id))), media_type="application/json")


@router.get("/runs/{run_id}/export/policy.yaml", summary="Export policy YAML")
def policy_export(run_id: str, connection: sqlite3.Connection = Depends(get_db)) -> Response:
    """Download the run policy YAML."""
    run = _run(connection, run_id)
    return Response(export_policy(run.get("summary", {}).get("policy", {})),
                    media_type="application/yaml")


@router.get("/runs/{run_id}/export/guard.py", summary="Export pure Python guard")
def guard_export(run_id: str, connection: sqlite3.Connection = Depends(get_db)) -> Response:
    """Download a dependency-free guard function."""
    return Response(guard_snippet(_armor(_run(connection, run_id))),
                    media_type="text/x-python")


@router.get("/stats/leaderboard", summary="List run leaderboard")
def leaderboard(connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    """Return completed runs sorted by resilience score."""
    rows = connection.execute("SELECT data FROM runs").fetchall()
    runs = [json.loads(row[0]) for row in rows]
    return sorted(runs, key=lambda run: run.get("summary", {}).get("train", 0), reverse=True)


@router.get("/stats/trends", summary="Get score trends")
def trends(connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    """Return run score points in creation order."""
    rows = connection.execute("SELECT data FROM runs ORDER BY rowid").fetchall()
    return [{"run_id": run["id"], "mode": run["mode"],
             "score": run.get("summary", {}).get("train", 0)}
            for run in (json.loads(row[0]) for row in rows)]


@router.get("/stats/heatmap", summary="Get fault family heatmap data")
def heatmap(connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Return current deterministic fault families for UI heatmaps."""
    rows = connection.execute("SELECT data FROM runs").fetchall()
    runs = [json.loads(row[0]) for row in rows]
    scores = [run.get("summary", {}).get("train", 0) for run in runs]
    return {"families": ["injection", "timeout", "schema_fuzz"],
            "run_count": len(runs), "scores": scores}


@router.get("/demo/recordings", summary="List demo recordings")
def list_recordings(connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    """Return locally stored run recordings."""
    connection.execute(
        "CREATE TABLE IF NOT EXISTS recordings "
        "(id TEXT PRIMARY KEY, run_id TEXT NOT NULL, data TEXT NOT NULL)"
    )
    rows = connection.execute("SELECT id,run_id,data FROM recordings ORDER BY id").fetchall()
    return [
        {"id": row[0], "run_id": row[1], "events": cast(list[Any], json.loads(row[2]))}
        for row in rows
    ]


@router.post("/demo/record", summary="Record a run's event stream")
def record(body: RecordRequest,
           connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Persist a replayable copy of a run's event history."""
    run_id = body.run_id
    connection.execute(
        "CREATE TABLE IF NOT EXISTS recordings "
        "(id TEXT PRIMARY KEY, run_id TEXT NOT NULL, data TEXT NOT NULL)"
    )
    events = connection.execute(
        "SELECT data FROM events WHERE run_id=? ORDER BY seq", (run_id,)
    ).fetchall()
    if not events:
        raise NotFoundError(f"no events for run {run_id}")
    recording_id = str(uuid4())
    data = json.dumps([json.loads(row[0]) for row in events])
    connection.execute("INSERT INTO recordings VALUES(?,?,?)", (recording_id, run_id, data))
    connection.commit()
    return {"id": recording_id, "run_id": run_id, "event_count": len(events)}


@router.post("/demo/replay/{recording_id}", summary="Replay a demo recording")
def replay(recording_id: str, speed: float = 1.0,
           connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """Return the recording event sequence for a UI replay client."""
    row = connection.execute("SELECT data FROM recordings WHERE id=?", (recording_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"recording {recording_id} was not found")
    return {"id": recording_id, "speed": max(0.1, min(10.0, speed)), "events": json.loads(row[0])}
