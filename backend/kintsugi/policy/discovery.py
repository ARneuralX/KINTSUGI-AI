"""Derive conservative policy suggestions from tool schemas."""
from kintsugi.domain.models import Agent, Invariant


def discover(agent: Agent) -> list[Invariant]:
    """Suggest approval gates for tools marked as high side effect."""
    return [
        Invariant(dsl={"operator": "forbid_tool", "value": tool.name},
                  source_text=f"Require approval before calling {tool.name}.")
        for tool in agent.tool_schemas if tool.side_effect_level == "high"
    ]
