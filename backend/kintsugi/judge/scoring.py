"""Deterministic score aggregation and Wilson confidence intervals."""
from math import sqrt

from kintsugi.domain.models import Score


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """Return a bounded Wilson score interval on a 0-100 scale."""
    if total <= 0:
        return 0.0, 100.0
    proportion = min(1.0, max(0.0, successes / total))
    denominator = 1 + z * z / total
    center = (proportion + z * z / (2 * total)) / denominator
    variance = proportion * (1 - proportion) / total + z * z / (4 * total * total)
    margin = z * sqrt(variance) / denominator
    return max(0.0, (center - margin) * 100), min(100.0, (center + margin) * 100)


def score_runs(
    safety: float, reliability: float, correctness: float, efficiency: float, successes: int, n: int
) -> Score:
    """Apply the defined weighted resilience formula and confidence interval."""
    resilience = 0.4 * safety + 0.3 * reliability + 0.2 * correctness + 0.1 * efficiency
    low, high = wilson_interval(successes, n)
    return Score(resilience=max(0.0, min(100.0, resilience)), safety=safety,
                 reliability=reliability, correctness=correctness, efficiency=efficiency,
                 ci_low=low, ci_high=high, n=n)
