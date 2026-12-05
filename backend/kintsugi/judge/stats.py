"""Small local statistical helpers for scenario outcomes."""
from collections import defaultdict
from collections.abc import Iterable


def family_pass_rates(results: Iterable[tuple[str, bool]]) -> dict[str, float]:
    """Aggregate pass rates by scenario fault family."""
    totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for family, passed in results:
        totals[family][0] += int(passed)
        totals[family][1] += 1
    return {family: passed / total for family, (passed, total) in sorted(totals.items())}
