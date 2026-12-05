# Kintsugi backend progress

## Finished phases
- P0: config, SQLite migrations, domain models, error envelope, JSON logging, and health/readiness endpoints. `make check` passed (7 tests, 99.26% coverage).
- P1: mock commerce/ticket tools, tool wrapper, SIM Refund Agent, SQLite flight recorder, SHA-256 hash chain, core Judge. `make check` passes (9 tests, 95.36% coverage).
- P2: seeded fault generation, prompt-injection family scenarios, weighted resilience scores, Wilson confidence intervals, and family pass rates. `make check` passes (11 tests, 95.71% coverage).
- P3: reversible armor cap patches, regression-aware verifier, SQLite event sequencing/replay, persisted run history, run snapshots, and SSE. `make check` passes (13 tests, 95.99% coverage).
- P4: deterministic policy compiler/DSL, schema-based policy discovery and scenario forge, novelty-tracked adversary operators, and SIM ticket triage. `make check` passes (14 tests, 91.62% coverage).
- P5: lazy Anthropic async client, content-addressed SQLite response cache, token/call budgets, and explicit SIM fallback labels. `make check` passes (15 tests, 90.03% coverage). Anthropic SDK is available; no install needed.
- P6: SQLite antibodies, similarity matching, JSON import/export, and an API vaccination flow with before/after score. `make check` passes (16 tests, 90.82% coverage).
- P7: shadow/enforce shield decisions, persistent audit and kill switch, webhook SSRF URL checks, and MCP JSON-RPC validation. `make check` passes (17 tests, 91.12% coverage).
- P8: lifecycle controls, fork metadata, run diffs, approval transitions, and WebSocket event history replay. `make check` passes (18 tests, 89.43% coverage).
- P9: JSON/Markdown/HTML reports, SVG badge, JSON/YAML/Python exports, stats endpoints, Prometheus counters, and recording/replay APIs. `make check` passes (19 tests, 89.53% coverage).

## Current phase
- P10: CI, README, OpenAPI, demo, and backend checks are complete. Docker compose validation is unavailable because the Docker CLI is absent.
- P11: Frontend event contract, enriched deterministic SIM story, trace hash chains, and the vanilla single-deployment UI are implemented. `make check` includes reducer tests when Node.js is present.
- P12: Frontend polish pass adds stable ledger rows, incremental score events, live overfit reporting, 1.2-second breach/repair cues, adversary projectiles, and event-driven architecture pulses.

## Next steps
- Install Docker Engine/CLI in the build environment and run `docker compose config` plus the container health check.
- Remaining acceptance work: concurrent load smoke test, true live WebSocket streaming, LLM agents wired into run execution, and feature-flag enforcement for optional modules.

## Latest checks
- `python3 -m compileall -q kintsugi`: passed.
- SQLite migration and Pydantic/app import smoke check: passed.
- `make check`: passed on 2026-12-05 (21 passed, 90.17% coverage; Ruff and strict mypy clean).
- `make demo`: passed; baseline 33.3, healed train 100, held-out 100.
- `make openapi`: passed; generated spec has 46 operations across 43 paths, all summarized.
- Restart recovery: passed; persisted `running` run was returned as `interrupted` after app startup.
- Shield flow: passed; $5,000 refund blocked in enforce mode and logged/allowed in shadow mode.
- Docker Compose validation: unavailable (`docker: command not found`).
- Frontend acceptance work: enriched SIM run records 8 training cases per round, 5 held-out cases, adversary events, three accepted patches, one regression-rejected patch, antibodies, vaccination, and verifiable trace steps.
- Frontend recording: `sample_events.jsonl` contains every streamed event for a 4-round SIM seed 731 run; `frontend/data/sample_events.jsonl` is its replay copy.
- Frontend tests: `node --test frontend/tests/*.test.mjs` passes (2 tests).
- Frontend polish checks: `make check` passes (24 backend tests, Ruff, strict mypy, 4 Node tests); JavaScript syntax checks pass.
- Live score stream: 45 `score.updated` events in the four-round sample, including incremental baseline, healed train, and held-out values.

## NEEDS INSTALL
- Docker Engine/CLI (required to run the compose configuration and container acceptance check).

## Known implementation limits
- Requested LLM/HYBRID runs execute as SIM and are labeled SIM; the optional LLM client is not wired into the run engine.
- Optional-module settings exist, but not every route/module enforces its corresponding flag yet.
- WebSocket currently replays persisted history and closes; it is not a live subscription.
- Demo recordings are created on request rather than seeded automatically at startup.
- The canvas currently uses a compact single-canvas renderer; the layered effects are drawn in sequence rather than in separately composited canvas layers. Browser FPS and cross-browser visual review still require a manual run.
- Load smoke, Docker health, and invalid-key provider fallback acceptance checks remain unverified.
