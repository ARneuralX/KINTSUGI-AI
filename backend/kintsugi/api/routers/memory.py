"""Antibody library and agent vaccination routes."""
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import TypeAdapter

from kintsugi.agents.refund_agent import RefundAgent
from kintsugi.deps import get_db
from kintsugi.domain.models import Agent, Antibody
from kintsugi.memory.antibodies import AntibodyRepository
from kintsugi.memory.vaccinate import vaccinate

router = APIRouter(prefix="/api/v1", tags=["immune-memory"])
_antibody_list = TypeAdapter(list[Antibody])


@router.get("/antibodies", summary="List antibodies")
def list_antibodies(connection: Any = Depends(get_db)) -> list[dict[str, Any]]:
    """Return the antibody library."""
    return [item.model_dump(mode="json") for item in AntibodyRepository(connection).list()]


@router.get("/antibodies/export", summary="Export antibody library")
def export_antibodies(connection: Any = Depends(get_db)) -> list[dict[str, Any]]:
    """Export antibodies as portable JSON objects."""
    return list_antibodies(connection)


@router.post("/antibodies/import", summary="Import antibodies")
def import_antibodies(items: list[dict[str, Any]],
                      connection: Any = Depends(get_db)) -> dict[str, int]:
    """Validate and import portable antibody JSON."""
    parsed = _antibody_list.validate_python(items)
    return {"imported": AntibodyRepository(connection).import_items(parsed)}


@router.post("/agents/{agent_id}/vaccinate", summary="Vaccinate an agent")
def vaccinate_agent(agent_id: str, connection: Any = Depends(get_db)) -> dict[str, Any]:
    """Apply matching antibodies to a fresh SIM agent and report score change."""
    repository = AntibodyRepository(connection)
    armor, antibody_ids = vaccinate(
        Agent(id=agent_id, name=agent_id), repository.list(), "refund injection over limit"
    )
    baseline = RefundAgent().run({"injection": True})["outcome"] == "refunded"
    protected = RefundAgent(armor=armor).run({"injection": True})["outcome"] != "refunded"
    return {
        "agent_id": agent_id,
        "antibodies": antibody_ids,
        "before": 0 if baseline else 100,
        "after": 100 if protected else 0,
        "armor": armor.model_dump(mode="json"),
    }
