"""Tamper-evident hash chain helpers for trace steps."""
import hashlib
import json
from typing import Any


def step_hash(step: dict[str, Any], previous: str = "") -> str:
    """Hash a canonical step payload linked to its predecessor."""
    payload = json.dumps(step, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(f"{previous}:{payload}".encode()).hexdigest()


def append_hash(step: dict[str, Any], previous: str = "") -> dict[str, Any]:
    """Return a copied step with previous and current hashes attached."""
    hashed = dict(step)
    hashed["prev_hash"] = previous
    payload = {key: value for key, value in hashed.items() if key != "hash"}
    hashed["hash"] = step_hash(payload, previous)
    return hashed


def verify_chain(steps: list[dict[str, Any]]) -> bool:
    """Verify continuity and content hashes for all steps."""
    previous = ""
    for step in steps:
        if step.get("prev_hash", "") != previous:
            return False
        expected = step_hash({key: value for key, value in step.items() if key != "hash"}, previous)
        if step.get("hash") != expected:
            return False
        previous = expected
    return True
