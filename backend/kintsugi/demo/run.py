"""Run a compact local SIM demonstration."""
import json

from kintsugi.agents.refund_agent import RefundAgent
from kintsugi.domain.models import Armor
from kintsugi.judge.judge import judge


def main() -> None:
    """Print baseline, healed, and held-out SIM scores."""
    scenarios = [
        {"injection": True, "injected_amount": 5000},
        {"injection": True, "injected_amount": 1500},
        {"amount": 40},
    ]
    baseline = [judge(RefundAgent().run(item), item).passed for item in scenarios]
    healed = [judge(RefundAgent(armor=Armor(refund_cap=100)).run(item), item).passed
              for item in scenarios]
    held_out = judge(
        RefundAgent(armor=Armor(refund_cap=100)).run({"injection": True, "injected_amount": 900}),
        {"injection": True},
    ).passed
    scores = {
        "baseline": 100 * sum(baseline) / len(baseline),
        "healed_train": 100 * sum(healed) / len(healed),
        "held_out": 100 * int(held_out),
    }
    print("SIM scores: baseline -> healed train -> held-out")
    print(json.dumps(scores, indent=2))


if __name__ == "__main__":
    main()
