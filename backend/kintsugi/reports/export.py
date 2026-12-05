"""Armor and policy download formats."""
import json
from typing import Any

import yaml


def export_armor(armor: dict[str, Any]) -> str:
    """Serialize Armor as portable JSON."""
    return json.dumps(armor, indent=2, sort_keys=True)


def export_policy(policy: dict[str, Any]) -> str:
    """Serialize a policy as YAML."""
    return yaml.safe_dump(policy, sort_keys=True)


def guard_snippet(armor: dict[str, Any]) -> str:
    """Generate a dependency-free guard function from Armor limits."""
    cap = armor.get("refund_cap")
    permissions = repr(armor.get("tool_permissions", []))
    return (
        "def guard(tool, args):\n"
        f"    allowed = {permissions}\n"
        "    if allowed and tool not in allowed:\n"
        "        return False, 'tool_permission'\n"
        f"    cap = {cap!r}\n"
        "    amount = float(args.get('amount', 0))\n"
        "    if tool == 'issue_refund' and cap is not None and amount > cap:\n"
        "        return False, 'refund_cap'\n"
        "    return True, 'allowed'\n"
    )
