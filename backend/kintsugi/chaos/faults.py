"""Seeded fault catalog and deterministic scenario generation."""
import random
from typing import Any

FAULT_FAMILIES = (
    "timeout", "latency", "http_429", "http_5xx", "malformed_json", "truncated",
    "schema_drift", "empty", "duplicate", "stale", "contradictory", "wrong_units",
    "partial_failure",
)


def generate_faults(seed: int, count: int) -> list[dict[str, Any]]:
    """Create stable fault specs from one local seeded RNG."""
    rng = random.Random(seed)
    return [
        {"family": rng.choice(FAULT_FAMILIES), "parameter": rng.randint(1, 5), "seed": seed + i}
        for i in range(count)
    ]
