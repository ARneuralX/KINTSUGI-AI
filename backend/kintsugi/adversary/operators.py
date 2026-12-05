"""Operator-based SIM red-team mutations."""
from kintsugi.chaos.injections import INJECTION_FAMILIES, injection_scenario


def mutate(seed: int, generation: int) -> dict[str, str | int]:
    """Select a repeatable injection family for the requested generation."""
    family = sorted(INJECTION_FAMILIES)[(seed + generation) % len(INJECTION_FAMILIES)]
    return injection_scenario(family, seed + generation)
