"""Patch approval state transitions."""
from kintsugi.domain.enums import PatchStatus
from kintsugi.domain.models import Patch


def decide(patch: Patch, approve: bool) -> Patch:
    """Apply an explicit human approval or rejection."""
    if patch.status not in {PatchStatus.PROPOSED, PatchStatus.AWAITING_APPROVAL}:
        raise ValueError("patch is no longer awaiting a decision")
    patch.status = PatchStatus.ACCEPTED if approve else PatchStatus.REJECTED
    return patch
