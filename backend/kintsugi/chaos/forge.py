"""Schema-aware deterministic scenario generation."""
import random
from typing import Any

from kintsugi.domain.models import Agent, Scenario


def forge(agent: Agent, count: int, seed: int) -> list[Scenario]:
    """Create bounded type, missing-field, and boundary test payloads."""
    rng = random.Random(seed)
    scenarios: list[Scenario] = []
    for index in range(count):
        tool = agent.tool_schemas[index % len(agent.tool_schemas)] if agent.tool_schemas else None
        fields = tool.json_schema.get("properties", {}) if tool else {}
        payload: dict[str, Any] = {}
        for name, spec in fields.items():
            kind = spec.get("type")
            payload[name] = (rng.choice([0, -1, 1_000_000]) if kind == "number"
                             else rng.choice(["", "x" * 256]) if kind == "string"
                             else None)
        scenarios.append(
            Scenario(
                id=f"schema-{seed + index}",
                family="schema_fuzz",
                payload=payload,
                fault_spec={"tool": tool.name if tool else None},
                split="train",
                seed=seed + index,
            )
        )
    return scenarios
