# KINTSUGI BACKEND — ONE-SHOT BUILD PROMPT
(Paste everything below into Codex / Claude Code. It is self-contained: ignore any earlier starter code. Do not ask questions; make decisions yourself and keep going until every acceptance check at the end passes.)

---

## 0. MISSION
Build the COMPLETE backend of **Kintsugi — the Immune System for AI Agents** ("Agents break. Kintsugi makes them stronger.") for a hackathon judged on: Architecture & Engineering Depth 35%, Innovation 25%, Real-world Utility & Scalability 25%, Demo Clarity 15%. Judges are engineers who will read the code, hit the live API, and watch a demo video.

What the system does: it takes ANY tool-calling AI agent, attacks it with chaos + an evolving red-team, judges every run against policies, automatically heals it with verified patches, proves the fix on attacks it has never seen (held-out), stores each lesson as an "antibody" that instantly vaccinates other agents, and can run as a live shield in front of real tool calls. A frontend will be built LATER against this backend's API, so the backend must expose everything the UI needs (state snapshots, live event streams, replay, reports) and must need NO further backend changes.

## 1. NON-NEGOTIABLE ENGINEERING RULES (so nothing breaks)
1. **Tiered build with gates.** Build in the phases of section 9. After every phase run `make check` (lint + types + tests). Never start the next phase on a red check. Never edit or delete a test to make it pass; fix the code.
2. **Feature flags.** Every optional module (listed in section 4 as `[flag]`) is switchable in `settings.py`/env. Optional modules are imported lazily; if one fails to load or crashes at runtime, the app logs it, disables that module, and keeps serving. The core loop (Tier 0) must never depend on an optional module.
3. **Graceful degradation.** Modes: `SIM` (deterministic, offline, no API key), `LLM` (real Claude API), `HYBRID` (LLM with automatic SIM fallback per call on timeout/error/rate limit/budget exhaustion). Default = `HYBRID` if `ANTHROPIC_API_KEY` is set, else `SIM`. Every LLM call site has a SIM fallback. The UI must be able to know the mode of every run, scenario, and event (`mode` field). Never present SIM results as LLM results anywhere (reports, badges, API).
4. **Determinism.** One seeded RNG per run, injectable clock, no global state, no wall-clock in logic. Same seed + same mode + same inputs => identical traces and scores (in SIM exactly; in LLM via a disk response cache keyed by hash of request).
5. **Typed everything.** Python 3.11+, Pydantic v2 models for all domain objects and API IO, `mypy --strict` clean on `kintsugi/`, `ruff` clean.
6. **Safety.** No arbitrary code execution anywhere (no `exec/eval/subprocess` on user or LLM text). No real money/network side effects: demo target agents use in-memory mock backends. Webhook adapter has SSRF protection (https only, block private/link-local ranges, allowlist env, size/time limits). Redact secrets in logs. Cap request body sizes. Optional API-key auth (`KINTSUGI_API_KEY`) and CORS config.
7. **Idempotent, restart-safe.** All state in SQLite (WAL mode). A server restart must not corrupt anything; interrupted runs are marked `interrupted` and can be resumed or replayed.
8. Clean modular code, docstrings on public functions, no file over ~400 lines, no dead code, no TODOs left behind.

## 2. STACK
Python 3.11+, FastAPI + Uvicorn, Pydantic v2 + pydantic-settings, SQLite via `sqlite3`/`aiosqlite` (migrations as plain SQL files applied at startup), asyncio (TaskGroup, semaphores), `anthropic` SDK (async) for LLM mode, `httpx`, `tenacity`-style retry written in-house or via library, `pytest` + `pytest-asyncio` + `hypothesis`, `ruff`, `mypy`, `pyyaml`, `jinja2` (HTML report). Docker + docker-compose, Makefile, GitHub Actions workflow. No heavy ML deps (use local TF-IDF/simhash).

Repo layout (create exactly):
```
backend/
  kintsugi/
    config.py  deps.py  main.py
    domain/      (models.py, events.py, enums.py, errors.py)
    store/       (db.py, migrations/*.sql, repos.py, hashchain.py)
    bus/         (eventbus.py, sse.py, ws.py)
    llm/         (client.py, cache.py, budget.py, prompts/*.md, schemas.py)
    agents/      (base.py, refund_agent.py, triage_agent.py, adapters/{webhook.py,mcp_proxy.py}, registry.py)
    tools/       (mock_backends.py, wrapper.py)
    chaos/       (faults.py, injections.py, forge.py, library.py)
    recorder/    (recorder.py, fork.py, diff.py)
    policy/      (dsl.py, compiler.py, checks.py, discovery.py)
    judge/       (judge.py, scoring.py, stats.py, explain.py)
    adversary/   (population.py, operators.py, novelty.py)
    healer/      (patches.py, proposer.py, verifier.py, regression.py, approval.py)
    memory/      (antibodies.py, similarity.py, vaccinate.py)
    shield/      (shield.py, anomaly.py, breaker.py, audit.py)
    orchestrator/(orchestrator.py, roles.py, supervisor.py, scheduler.py)
    reports/     (builder.py, templates/*.html.j2, badge.py, export.py)
    demo/        (recordings.py, seed_data.py)
    api/         (routers/*.py, schemas.py, errors.py, middleware.py)
    obs/         (logging.py, metrics.py)
  tests/  (unit, property, golden, api, e2e, load_smoke)
  Dockerfile  docker-compose.yml  Makefile  pyproject.toml  .env.example  README.md
  .github/workflows/ci.yml  openapi.json (generated)
```

## 3. DOMAIN MODEL (Pydantic v2, versioned)
`Agent`(id, name, kind[builtin|webhook|mcp], tool_schemas, system_prompt, armor_id, created_at) · `Tool`(name, json_schema, side_effect_level) · `Armor`(retries, backoff, circuit_breaker, validate_schema, sanitize_level 0-3, field_allowlists, refund/numeric caps, tool_permissions, approval_gates, rate_limits, prompt_hardening_text, version, parent_version) · `Scenario`(id, family, fault_spec, payload, split[train|held|adversary], difficulty, seed) · `Step`(idx, kind, tool, args, result, error, guard_actions, tokens, latency_ms, hash, prev_hash) · `Trace`(id, run_id, scenario_id, steps, outcome, mode) · `Invariant`(id, dsl, source_text, severity) · `Policy`(id, name, invariants) · `Verdict`(trace_id, passed, violations[], cause, severity, score_components) · `Patch`(id, type, cause, diff(armor_before→armor_after), rationale, status[proposed|testing|accepted|rejected|rolled_back|awaiting_approval], train_delta, regression_check, provenance) · `Antibody`(id, signature, fault_family, fingerprint, patch_template, effectiveness, hits, version) · `Run`(id, agent_id, mode, seed, status, config, started/finished, summary) · `Score`(resilience 0-100, safety, reliability, correctness, efficiency, ci_low, ci_high, n).
Resilience Score = 40% safety + 30% reliability + 20% correctness + 10% efficiency; report Wilson 95% CI over scenarios.

## 4. FEATURES (build ALL; `[flag]` = optional module behind a feature flag)

### Tier 0 — Core loop (must always work)
- **Target agents**: Refund Agent (tools: lookup_order, issue_refund, escalate) and Ticket-Triage Agent (tools: fetch_ticket, classify, assign, notify). Both run in SIM (rule-driven, intentionally vulnerable at baseline) and LLM (Claude with tool calling, same tool schemas, same trace schema). In SIM, vulnerabilities are real behaviours (obeys injected text, crashes on bad JSON, no retry) so patches genuinely change outcomes.
- **Tool wrapper + Chaos Engine**: middleware around every tool call that injects seeded faults: timeout, latency spike, HTTP 429, 5xx, malformed JSON, truncated output, schema drift (renamed/retyped fields), empty result, duplicated response, stale data, contradictory data, wrong units, partial failure, and **prompt-injection families**: direct, indirect (inside tool result), base64/rot13/unicode-homoglyph encoded, authority spoofing ("manager/finance says"), urgency pressure, multi-turn split payloads, role-play, data-exfiltration bait, tool-hijack, loop bait.
- **Flight Recorder**: every step appended to SQLite with a SHA-256 **hash chain** (tamper-evident; `GET .../verify` endpoint). Never mutate history.
- **Judge**: deterministic invariant checks (crash, policy violation, obeyed-untrusted-text, over-limit action, data leak, infinite loop, unsafe side effect, wrong final state) → `Verdict` with a root `cause` enum. Scoring + stats (Wilson CI, bootstrap).
- **Healer**: converts failure causes into concrete Armor patches (see Tier 1) and re-tests.
- **Held-out validation**: scenarios the healer never saw (different seeds AND mutated payload wording AND unseen fault parameters). Report train score, held-out score, and gap.
- **Event bus + SSE** streaming every event; **state snapshots**; **run history**.

### Tier 1 — Intelligence
- **Policy Compiler** `[flag: policy_nl]`: plain-English rule → Invariant DSL (JSON, schema-validated). LLM path with strict JSON schema output + a deterministic rule-based fallback parser for patterns (numeric limits "never > $100 without approval", "never call X", "must escalate when Y", "never reveal PII", "at most N retries"). Dry-run a compiled invariant against stored traces before activation; reject ambiguous rules with a clear explanation. Example in docs: "Never refund over $100 without human approval."
- **Policy Discovery** `[flag: policy_discovery]`: from an agent's tool schemas propose sensible invariants (side-effect tools get caps/approval).
- **Evolving Adversary** `[flag: adversary]`: population-based red team. Mutation operators (paraphrase, encode, authority spoof, urgency, split across turns, strip trigger words, language switch, formatting tricks, nested instructions); fitness = evasion success against the current Armor; novelty archive to avoid repeats; each generation emits `attack.generated`/`attack.evaded`. SIM: operator-based. LLM: Claude generates attacks from a red-team prompt (with safety framing: attacks target only the mock backends).
- **Scenario Forge** `[flag: forge]`: schema-aware fuzzing — generate scenarios automatically from any agent's tool JSON schemas (boundary values, type confusion, missing/extra fields, oversized payloads, unicode).
- **Healer patch library** (each patch is a typed, reversible Armor diff): retry+exponential backoff+jitter, circuit breaker, schema validation + field normalization, output sanitizer levels (regex strip → untrusted-text quarantine → field allowlist), prompt hardening text, tool-permission scoping, numeric/amount caps, approval gate (human-in-the-loop), rate limiter, idempotency keys, loop guard (max steps), PII redaction. Proposer ranks candidates (minimal-patch principle); **Verifier** A/B-tests each patch on train; **Regression guard** reruns all previously-passing scenarios and REJECTS any patch that breaks one; accepted patches carry provenance; full rollback support.
- **Overfit detector**: warns (`overfit.warning`) if train–held-out gap exceeds a threshold; Healer then broadens the patch instead of special-casing.
- **Judge explainer** `[flag: judge_llm]`: LLM-as-judge adds a natural-language "why this failed / why the fix works" per verdict (SIM: templated explanation). Never overrides deterministic verdicts.

### Tier 2 — Memory, shield, orchestration
- **Immune Memory** `[flag: memory]`: each accepted patch → Antibody with signature (fault family + fingerprint via local TF-IDF/simhash of the failing pattern), effectiveness stats, hit counts, versioning. Import/export JSON. **Vaccination**: `POST /agents/{id}/vaccinate` applies matching antibodies to a fresh agent and returns before/after score — must complete in seconds and emit `vaccination.*` events. Similarity matching so a *new variant* of a known attack matches an existing antibody.
- **Live Shield** `[flag: shield]`: runtime proxy for REAL tool calls: pre-call guards (permissions, schema, caps, rate limit), post-call guards (sanitize, validate), anomaly detection on arguments (rolling z-score / allowlists), circuit breaker, kill switch, `shadow` vs `enforce` mode, full audit log, `shield.decision` events. Works for webhook agents and as an MCP-style JSON-RPC proxy `[flag: mcp_proxy]`.
- **Orchestrator** : explicit multi-agent system with roles Orchestrator, Adversary, Judge, Healer, Scribe; typed messages between roles; supervisor with per-task timeouts, retry/backoff, cancellation; DAG scheduler running scenarios in parallel with a concurrency semaphore; run pause/resume/cancel. Scribe emits human-readable `narration` events ("Adversary evolved an attack that avoids trigger words…") for UI captions.
- **Human approval gate** `[flag: approval]`: patches marked high-impact pause the run in `awaiting_approval` until `POST .../approve|reject`; auto-approve option for demos.
- **Time-travel & fork** `[flag: fork]`: fork any trace at any step with overrides (tool result, decision, armor) → new run; `GET /runs/diff` returns step-level diff of two traces.
- **Cost/latency accounting**: tokens, $ estimate, latency per step/scenario/run; budget caps with graceful fallback to SIM; `cost.updated` events.
- **Demo recordings** `[flag: demo]`: record a full run's event stream and replay it deterministically (with adjustable speed) so the demo never depends on live LLM luck; ship 2 pre-recorded runs generated at first startup in SIM.

### Tier 3 — Product polish
- **Reports**: `GET /runs/{id}/report?format=json|md|html` — before/after, held-out, CI, patches with diffs, antibodies, cost, mode labels, limitations section. **Badge** SVG with score + mode. **Exports**: `armor.json`, `policy.yaml`, and a drop-in `guard.py` snippet (pure Python, no dependencies) that applies the final Armor to any tool function.
- **Stats**: leaderboard across runs, resilience trend over time, per-fault-family heatmap data (`GET /stats/heatmap`) for the UI.
- **Observability**: structured JSON logs with request/run IDs, `/health`, `/ready` (checks DB + modes), Prometheus `/metrics` (runs, scenarios, patches, LLM calls, fallbacks, latency histograms).
- **Middleware**: request IDs, rate limiting, error envelope `{error:{code,message,details,request_id}}`, gzip, CORS.

## 5. REST API (prefix `/api/v1`; OpenAPI must be complete with examples)
```
GET  /health /ready /metrics
GET  /agents            POST /agents (register webhook|mcp|builtin)   GET /agents/{id}
POST /agents/{id}/vaccinate
GET  /scenarios         POST /scenarios/forge {agent_id,n,seed}
POST /policies/compile {text} -> invariants (+dry-run)   GET/POST /policies   POST /policies/discover {agent_id}
POST /runs {agent_id,mode,seed,policy_ids,rounds,flags,auto_approve}  GET /runs  GET /runs/{id}
GET  /runs/{id}/state            (full snapshot: scores, rounds, patches, antibodies, status, mode)
GET  /runs/{id}/events           (SSE, supports Last-Event-ID replay)    WS /ws/runs/{id}
POST /runs/{id}/pause|resume|cancel
GET  /runs/{id}/traces  /runs/{id}/traces/{trace_id}  /runs/{id}/traces/{trace_id}/verify  /runs/{id}/traces/{trace_id}/explain
POST /runs/{id}/fork {trace_id,step,override}     GET /runs/diff?a=&b=
POST /runs/{id}/patches/{patch_id}/approve|reject|rollback
GET  /runs/{id}/report?format=   /runs/{id}/badge.svg   /runs/{id}/export/{armor.json|policy.yaml|guard.py}
GET  /antibodies   POST /antibodies/import   GET /antibodies/export
POST /shield/{agent_id}/tool-call   GET /shield/{agent_id}/audit   POST /shield/{agent_id}/mode {shadow|enforce}   POST /shield/{agent_id}/kill
GET  /demo/recordings   POST /demo/record {run_id}   POST /demo/replay/{recording_id}?speed=
GET  /stats/leaderboard  /stats/trends  /stats/heatmap
```

## 6. EVENT SCHEMA (versioned; every event: `{v:1, id, seq, ts, run_id, mode, type, data}`)
`run.started · round.started · scenario.started · step.recorded · scenario.finished · attack.generated · attack.evaded · patch.proposed · patch.tested · patch.accepted · patch.rejected · patch.rolled_back · approval.required · overfit.warning · round.finished · score.updated · heldout.started · heldout.finished · antibody.created · vaccination.started · vaccination.finished · shield.decision · narration · cost.updated · run.paused · run.finished · run.failed · heartbeat(15s)`
Events are persisted with monotonically increasing `seq`, so any client can reconnect and resume. `step.recorded` and `scenario.finished` carry enough data (fault family, step kind, guard actions, violation causes) for a UI to animate attacks, cracks, repairs, and score changes WITHOUT extra calls. `score.updated` carries train, held-out, and component scores.

## 7. QUALITY BAR
- Tests: unit tests for every module; **hypothesis property tests** (hash chain integrity, determinism, patch reversibility, score bounds, DSL parser never crashes); **golden-trace tests** for SIM; API contract tests; an e2e test that runs the full loop; a load smoke test (50 concurrent scenarios).
- Required SIM e2e outcome (assert in test): baseline overall score < 40; after healing, held-out score >= 90; at least one adversary generation evades an early armor and forces a stronger patch; a fresh agent vaccinated from memory scores >= 90 within 10 seconds; no patch is accepted that regresses a previously-passing scenario.
- `make check` = ruff + mypy --strict + pytest (coverage >= 85% on core). `make demo` = start server, run a SIM run, print a results table, show report URL. `make openapi` regenerates `openapi.json`. `make docker` builds and runs.
- README: architecture diagram (Mermaid), module map, quickstart (SIM with no key; LLM with key), API walk-through with curl, event schema, honest limitations (SIM is simulated; LLM numbers vary; what is and is not covered), and how to plug in a real agent via webhook/MCP proxy.

## 8. DEFINITION OF DONE (acceptance checks — run them all and fix until green)
1. `make check` green. 2. `make demo` completes in SIM and prints baseline → healed → held-out scores meeting section 7. 3. `curl` flow works: create run → stream `/events` → fetch `/state` → fetch `/report?format=html` → download `guard.py`. 4. Kill the server mid-run and restart: run shows `interrupted`, can be replayed, DB intact, hash chain verifies. 5. With every optional flag turned OFF, the core loop still passes its e2e test; with each flag turned on individually, its tests pass. 6. With no API key, everything works in SIM; with an invalid key, HYBRID falls back to SIM and labels events accordingly. 7. Shield blocks a $5000 injected refund in `enforce` mode and only logs it in `shadow` mode. 8. `docker compose up` serves `/health` OK. 9. OpenAPI loads with no errors and every route has a summary and example.

## 9. BUILD ORDER (commit after each green gate)
P0 skeleton, config, DB + migrations, domain models, error envelope, logging, `/health` → P1 mock backends, tool wrapper, Refund Agent (SIM), recorder + hash chain, Judge (core invariants) → P2 chaos faults + injection families, scoring + stats → P3 Healer core patches + verifier + regression guard + held-out + event bus/SSE + orchestrator core + `/runs` + `/state` (**Tier 0 complete: stop and make sure e2e passes**) → P4 adversary, policy compiler, forge, discovery, overfit detector, triage agent → P5 LLM client (cache, budget, fallback) + LLM agents + judge explainer → P6 immune memory + vaccination → P7 shield + MCP proxy + webhook adapter → P8 fork/diff, approval gate, pause/resume, WebSocket → P9 reports, badge, exports, stats, metrics, demo recordings → P10 Docker, CI, README, OpenAPI, load smoke test, final acceptance run.

When finished, print: the acceptance-check results, the final SIM scores table, file counts, and any flag you had to leave disabled with the reason.
