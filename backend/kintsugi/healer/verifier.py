"""Patch verification and regression guard."""
from collections.abc import Callable, Iterable

from kintsugi.domain.enums import PatchStatus
from kintsugi.domain.models import Armor, Patch
from kintsugi.healer.patches import apply_patch, rollback_patch


def verify_patch(
    patch: Patch,
    scenarios: Iterable[dict[str, object]],
    evaluate: Callable[[Armor, dict[str, object]], bool],
) -> tuple[bool, float]:
    """Accept only patches that improve training outcomes without regressions."""
    before = rollback_patch(patch)
    after = apply_patch(before, patch)
    cases = list(scenarios)
    prior = [evaluate(before, case) for case in cases]
    revised = [evaluate(after, case) for case in cases]
    regression = any(
        was_passing and not now_passing
        for was_passing, now_passing in zip(prior, revised)
    )
    delta = sum(revised) / max(1, len(revised)) - sum(prior) / max(1, len(prior))
    patch.regression_check = not regression
    patch.train_delta = delta
    patch.status = PatchStatus.ACCEPTED if not regression and delta > 0 else PatchStatus.REJECTED
    return patch.status == PatchStatus.ACCEPTED, delta
