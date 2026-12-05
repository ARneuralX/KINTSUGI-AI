# Kintsugi Backend

Kintsugi is a local-first safety and resilience workbench for tool-calling agents. The current
implementation provides a deterministic SIM target, attack scenarios, policy checks, patch
verification primitives, persisted runs/events, antibody vaccination, and a runtime shield.
All built-in tool effects stay in memory. FastAPI serves the placeholder UI in `frontend/` at `/`
alongside the API, so both use the same origin.

## Architecture

```mermaid
flowchart LR
  API[FastAPI] --> Runs[Run service]
  Runs --> Target[SIM target agents]
  Target --> Tools[Mock tools + seeded faults]
  Runs --> Judge[Deterministic judge]
  Judge --> Healer[Armor patches + verifier]
  Runs --> Store[(SQLite WAL)]
  Store --> Events[SSE / WebSocket replay]
  Store --> Reports[Reports and exports]
  Memory[Antibody library] --> Runs
  Memory --> Shield[Runtime shield]
```

## Module map

- `agents/`, `tools/`, and `chaos/`: mock refund/ticket agents, tool wrappers, and seeded scenarios.
- `judge/`, `healer/`, and `recorder/`: verdicts, patch verification, and tamper-evident trace steps.
- `memory/` and `shield/`: reusable defense templates and pre-call protection.
- `api/`: versioned routes for runs, SSE, controls, reports, memory, shield, and demo recordings.
- `store/`: SQLite setup and ordered SQL migrations.

## Quickstart

Run SIM without a key:

```sh
uvicorn kintsugi.main:app --reload
```

Set `ANTHROPIC_API_KEY` to enable the optional async client. A missing key, exhausted local budget,
or request failure returns the deterministic SIM response with mode `SIM`. The run endpoint defaults
to SIM; it does not silently present SIM results as LLM results.

## API walk-through

```sh
curl -s localhost:8000/api/v1/runs \
  -H 'content-type: application/json' \
  -d '{"agent_id":"refund-demo","mode":"SIM","seed":7}'
curl -N localhost:8000/api/v1/runs/RUN_ID/events
curl localhost:8000/api/v1/runs/RUN_ID/state
curl localhost:8000/api/v1/runs/RUN_ID/report?format=html
curl localhost:8000/api/v1/runs/RUN_ID/export/guard.py
```

Events are versioned JSON envelopes with monotonically increasing `seq`. SSE accepts
`Last-Event-ID` for replay. The shield supports `/api/v1/shield/{agent_id}/tool-call` in `shadow`
or `enforce` mode and records every decision.

## Checks and local demo

```sh
make check
make demo
make openapi
```

`make docker` runs the compose service and keeps the SQLite database in a named volume.

## Limitations

SIM uses hand-authored rules and in-memory mock tools; its scores do not measure a production
agent. The current LLM client is a narrow async text call and is not yet wired into run execution.
The current fork endpoint stores fork metadata rather than replaying a historical tool trace.
Webhook URLs are validated, but the adapter does not issue outbound requests. Statistical confidence
intervals are available, while demo run summaries use small fixed scenario sets. LLM behavior and
costs vary with provider responses. No arbitrary user code is executed.

## Plugging in an agent

Describe tool names and JSON schemas with the `Agent` model. Use the webhook URL validator before
configuring an external endpoint, or pass JSON-RPC requests through `validate_json_rpc`. For
production deployment, connect an approved transport to the shield and enforce bounded response
sizes, timeouts, and a host allowlist at the transport boundary.
