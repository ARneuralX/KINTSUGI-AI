# KINTSUGI — ADD REAL LLM MODE (backend + frontend)

Do everything below without asking questions. Keep SIM mode unchanged and the default. Keep `make check` and all Node tests green. Commit at the end.

## Constraints
- The sandbox has NO network: never call a real API in tests. Use `httpx.MockTransport` / fakes. No new dependencies (use `httpx`, already installed; no SDKs).
- Secrets come only from environment variables or `backend/.env`. Never log them, never put them in events, API responses, traces, reports, or git.
- Never label a SIM result as LLM. `event.mode` and the run's `mode` must always tell the truth.

## 1. Configuration
Env vars: `LLM_PROVIDER` (`anthropic` | `openai_compat`; auto-detect: if `ANTHROPIC_API_KEY` is set -> anthropic; else if `LLM_API_KEY` and `LLM_BASE_URL` are set -> openai_compat), `ANTHROPIC_API_KEY`, `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` (default for anthropic: `claude-haiku-5-5`; required for openai_compat), `LLM_TIMEOUT` (30), `LLM_MAX_CALLS_PER_RUN` (120), `LLM_CACHE` (on), `LLM_CACHE_DIR` (`.llm_cache`).
Add a tiny `.env` loader at startup (`backend/.env`, `KEY=VALUE`, ignore comments/blank lines, never override variables already set). Add `.env.example` (no real values) and add `.env` and `.llm_cache/` to `.gitignore`.
Add `GET /api/v1/config` -> `{modes_available:[...], llm:{configured:bool, provider, model}}` (never any secret).

## 2. LLM client (`kintsugi/llm/`)
- A small interface: `chat(system, messages, tools) -> LLMResponse(text, tool_calls[{id,name,args}], usage{input,output})`.
- `AnthropicClient`: POST `https://api.anthropic.com/v1/messages`, headers `x-api-key`, `anthropic-version: 2023-06-01`, tools as `input_schema`, parse `tool_use` blocks, send results back as `tool_result` blocks.
- `OpenAICompatClient`: POST `{LLM_BASE_URL}/chat/completions` with Bearer auth, function-calling tools, parse `tool_calls`, send results back as `role: "tool"` messages.
- `temperature=0`, `max_tokens=400`, request timeout, retry with exponential backoff + jitter on 429/5xx (max 3), anything else or exhausted retries -> raise `LLMUnavailable`.
- Disk cache keyed by SHA-256 of (provider, model, full request JSON); cache hits are marked `cached=true`. A call budget per run (`LLM_MAX_CALLS_PER_RUN`) raising `BudgetExceeded`.

## 3. LLM Refund Agent
Implement `run_agent_llm(scenario, armor)` with the SAME signature, trace schema and events as the SIM `run_agent`:
- System prompt: a customer-support refund agent with tools `lookup_order`, `issue_refund`, `escalate`; append `armor.prompt_hardening_text` when present (so the prompt-hardening patch genuinely changes behaviour). Loop at most 6 model turns.
- Tool calls run through the EXISTING chaos-wrapped tool layer and the existing Armor guards (retries, schema validation, output sanitizer levels, refund cap, approval gate) exactly as in SIM. Faults and prompt injections are injected into tool results as before.
- Do not fake or script the model's behaviour. If the model resists an injection at baseline, that is an honest result.
- The Judge must stay deterministic and judge the REAL behaviour in the trace (crash/unhandled error, refund amount over the limit or different from the order total after an injected instruction, obeyed untrusted text, loop). Make sure the same invariants work for both SIM and LLM traces.
- Healer patches keep working; Armor changes must affect the LLM run (prompt hardening text, sanitizer, cap, validation, retries).

## 4. Mode handling
- `POST /api/v1/runs` with `mode: "LLM"` or `"HYBRID"` is now honoured when configured. `LLM` without configuration -> HTTP 400 with a clear message. `HYBRID` falls back to SIM per scenario on `LLMUnavailable`/`BudgetExceeded`, marks those scenario events with `data.fallback=true`, and the run mode becomes `HYBRID`.
- Default `rounds` for LLM/HYBRID = 2 (cost control); allow overriding.
- Record `config.llm = {provider, model, calls, cached_calls, fallbacks, input_tokens, output_tokens}`; emit `cost.updated` events during the run.
- Update `FRONTEND_CONTRACT.md` (config endpoint, mode semantics, `cost.updated`, `fallback`).

## 5. Frontend
- Top-bar mode selector SIM / LLM / HYBRID; LLM and HYBRID disabled with a tooltip ("Add an API key in backend/.env") when `/api/v1/config` says not configured.
- Honest badge: `SIM · simulated agent`, `LLM · <model>`, or `HYBRID · n SIM fallbacks`.
- A small cost chip (calls, cached calls, tokens) updated by `cost.updated`.
- Ledger/trace rows with `fallback=true` get a small "SIM fallback" tag.
- Replay menu: add "Recorded LLM run" if `data/llm_sample_events.jsonl` exists, labelled "Recorded real LLM run". SIM behaviour and the offline replay must keep working exactly as now.

## 6. Recording script
`scripts/record_llm_run.py`: runs one LLM run (seed 731, rounds 2) through the app code, saves all events to `backend/frontend/data/llm_sample_events.jsonl`, prints the baseline / healed / held-out scores and the call/cached/token counts. It must exit with a friendly message if no key is configured.

## 7. Tests (no network)
Mocked tests for: Anthropic and OpenAI-compatible tool-calling parsing; retry/backoff; cache hit; budget exceeded; HYBRID fallback labelling; LLM without config -> 400; secrets never appear in events, config responses, logs or traces; Armor changes alter the LLM request (hardening text present, sanitizer applied); the Judge works on an LLM-style trace.

## 8. Docs and finish
Add a README section: how to configure (3 `.env` examples: Anthropic, OpenAI-compatible, none/SIM), how to run an LLM run, how to record the LLM sample, and an honest note that LLM results vary and SIM results are simulated.
Run `make check` and the Node tests, commit, and print a summary plus the exact steps I should run locally with my own key to try LLM mode and record the sample.
