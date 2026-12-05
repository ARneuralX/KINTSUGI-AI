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
agent. LLM mode uses provider tool-calling responses against the same in-memory tools, and its
scores vary with the configured model.
The current fork endpoint stores fork metadata rather than replaying a historical tool trace.
Webhook URLs are validated, but the adapter does not issue outbound requests. Statistical confidence
intervals are available, while demo run summaries use small fixed scenario sets. LLM behavior and
costs vary with provider responses. No arbitrary user code is executed.

## Plugging in an agent

Describe tool names and JSON schemas with the `Agent` model. Use the webhook URL validator before
configuring an external endpoint, or pass JSON-RPC requests through `validate_json_rpc`. For
production deployment, connect an approved transport to the shield and enforce bounded response
sizes, timeouts, and a host allowlist at the transport boundary.
# Live LLM runs

SIM remains the default and uses deterministic mock tools. To enable live model
calls, copy `.env.example` to `.env` and fill in exactly one provider block. The
backend reads `backend/.env` at startup; shell environment variables take
precedence. Never commit `.env`.

Gemini (OpenAI-compatible endpoint):

```dotenv
LLM_PROVIDER=gemini
LLM_API_KEY=your-gemini-key-here
# Optional; these are the Gemini defaults.
# LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
# LLM_MODEL=gemini-3.8-flash
```

OpenAI:

```dotenv
LLM_PROVIDER=openai
LLM_API_KEY=your-key-here
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=your-model-name
```

Anthropic:

```dotenv
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=your-key-here
LLM_MODEL=claude-haiku-5-5
```

Custom OpenAI-compatible API:

```dotenv
LLM_PROVIDER=openai_compat
LLM_API_KEY=your-key-here
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=your-model-name
```

No provider (SIM only): leave both key variables unset and omit `LLM_PROVIDER`.
`LLM_PROVIDER` accepts `gemini`, `openai`, `anthropic`, or `openai_compat`.
Gemini uses the OpenAI-compatible protocol with a default base URL and model;
other OpenAI-compatible providers require `LLM_BASE_URL` and `LLM_MODEL`.
`GET /api/v1/config` lists available modes and the provider label without exposing credentials.

Start the backend from `backend/` with `uvicorn kintsugi.main:app --reload`, then create a run:

```sh
curl -X POST http://127.0.0.1:8000/api/v1/runs \
  -H 'Content-Type: application/json' \
  -d '{"agent_id":"refund-demo","mode":"LLM","seed":731,"rounds":2}'
```

Use the returned `id` to read `http://127.0.0.1:8000/api/v1/runs/{id}/events`.
To capture a local recording for the UI replay menu, run from the repository
root with the backend virtual environment:

```sh
backend/.venv/bin/python scripts/record_llm_run.py
```

This writes `backend/frontend/data/llm_sample_events.jsonl` and prints measured
baseline, healed, held-out, and usage counters. LLM results vary by provider,
model, and response; SIM results are deterministic simulations, not live model
evaluations. Tests use mocked HTTP transports and never call a real provider.
