#!/usr/bin/env python3
"""Record a real configured LLM run through the local FastAPI application."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient  # noqa: E402
from kintsugi.config import get_settings, load_env_file  # noqa: E402
from kintsugi.main import app  # noqa: E402


def main() -> int:
    load_env_file(BACKEND / ".env")
    get_settings.cache_clear()
    settings = get_settings()
    if not settings.llm_configured:
        print("No LLM key is configured. Add provider credentials to backend/.env, then retry.")
        return 0
    with TestClient(app) as client:
        response = client.post("/api/v1/runs", json={
            "agent_id": "refund-demo", "mode": "LLM", "seed": 731, "rounds": 2,
        })
        if not response.is_success:
            print("LLM run could not be started. Check provider settings and try again.")
            return 1
        run = response.json()
        events_response = client.get(f"/api/v1/runs/{run['id']}/events")
        events = []
        for frame in events_response.text.split("\n\n"):
            line = next((row[6:] for row in frame.splitlines() if row.startswith("data: ")), None)
            if line:
                events.append(json.loads(line))
    usage = run.get("config", {}).get("llm", {})
    failure = usage.get("last_error")
    if run.get("status") != "completed" or usage.get("calls", 0) == 0:
        print(f"LLM run failed: {json.dumps(failure or run.get('summary', {}).get('error', 'run did not complete'), ensure_ascii=False)}")
        return 1
    target = BACKEND / "frontend" / "data" / "llm_sample_events.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(json.dumps(event, separators=(",", ":")) + "\n"
                              for event in events), encoding="utf-8")
    summary = run.get("summary", {})
    print(f"Recorded {len(events)} events to {target.relative_to(ROOT)}")
    print(f"Baseline: {summary.get('baseline', '—')} · Healed: {summary.get('train', '—')} · "
          f"Held-out: {summary.get('held_out', '—')}")
    print("Calls: {calls} · cached: {cached_calls} · input tokens: {input_tokens} · "
          "output tokens: {output_tokens}".format(**{
              key: usage.get(key, 0) for key in
              ("calls", "cached_calls", "input_tokens", "output_tokens")
          }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
