# KINTSUGI FRONTEND — ONE-SHOT BUILD PROMPT
(Paste into Codex in the repo root, with the backend virtualenv active. Do not ask questions; decide and keep going until every acceptance check in section 9 passes. Keep `make check` green at all times.)

---

## 0. MISSION
Build the frontend of **Kintsugi — the Immune System for AI Agents** ("Agents break. Kintsugi makes them stronger."). Judges are senior engineers and AI researchers who will open the live site, so it must look and feel like a **handcrafted, award-level product** — cinematic, animated, alive — and must NOT look AI-generated or template-made. It is served by the existing FastAPI backend at `/` (folder `backend/frontend/`), so one deployment serves API + UI.

## 1. HARD CONSTRAINTS
1. **Zero build step, zero npm dependencies.** The sandbox has no network. Use vanilla ES modules, CSS, SVG and Canvas 2D (optional WebGL for the background only, with Canvas fallback). No React, no Tailwind, no CDN scripts. Only allowed external resource: Google Fonts via `<link>` (with `display=swap` and strong local fallbacks so the site is fine offline).
2. Relative URLs only (`/api/v1/...`) so it works locally and on Render.
3. **All numbers and labels come from real events/API responses.** Never hardcode scores. Always show the run `mode` badge from `event.mode`; for `SIM` show "SIM · simulated agent" with a tooltip explaining it is a deterministic simulation, not a real LLM. Never imply otherwise.
4. Defensive parsing: unknown event types are ignored (logged to a hidden dev panel), missing fields default to `—`, malformed frames never crash the UI.
5. Do not modify existing backend behaviour except where Part A below says so. Run `make check` after Part A and at the end.

## 2. PART A — BACKEND EVENT ENRICHMENT (do this FIRST, small and safe)
The current sample run streams only 9 events / 6 types, which is too thin to animate. Inspect the existing code and make the SIM run emit the full story, using the event envelope `{v,id,seq,ts,run_id,mode,type,data}` already in `FRONTEND_CONTRACT.md`. Required event types and minimum `data` fields:
- `run.started {seed, agent_id, planned_rounds}`; `round.started {round}`; `round.finished {round, train_score}`
- `scenario.started {scenario_id, split, family, label}`; `step.recorded {scenario_id, idx, kind, tool, guard_actions[], ok}`; `scenario.finished {scenario_id, split, family, outcome, passed, cause, violations[], steps}`
  (`family` ∈ timeout, rate_limit, malformed_json, schema_drift, empty_result, prompt_injection, etc.)
- `attack.generated {generation, family, payload_preview, technique}`; `attack.evaded {generation, scenario_id}`
- `patch.proposed {patch_id, type, cause, rationale, armor_before, armor_after}`; `patch.tested {patch_id, train_before, train_after, regressions}`; `patch.accepted {patch_id}`; `patch.rejected {patch_id, reason}`
- `overfit.warning {train, held_out, gap}` (only when applicable)
- `heldout.started {count}`; `heldout.finished {score, ci_low, ci_high, n}`
- `score.updated {train, held_out, safety, reliability, correctness, efficiency}`
- `antibody.created {antibody_id, signature, family, patch_type}`; `vaccination.started {agent_id}`; `vaccination.finished {agent_id, before, after}`
- `narration {text}` (short human captions, e.g. "The adversary found a phrasing that avoids the keyword filter.")
- `run.finished {status}`
Requirements: a default demo run (`POST /api/v1/runs {"agent_id":"refund-demo","mode":"SIM","seed":731,"rounds":4}`) must produce ≥8 train scenarios, ≥5 held-out scenarios, ≥2 adversary generations that force a stronger patch, ≥3 accepted patches, ≥1 rejected patch (regression guard in action, if the engine supports it), antibodies, and a vaccination of a fresh agent. Keep SSE `?delay=` and `Last-Event-ID` working. Add tests, regenerate `backend/sample_events.jsonl`, update `FRONTEND_CONTRACT.md` with one real example per event type, commit. Also expose (or confirm existing) endpoints the UI will call: run state snapshot, trace fetch + hash-chain verify, policy compile, antibodies list, vaccinate, shield tool-call/mode/audit, report (html) and badge — document each in the contract.

## 3. PART B — VISUAL IDENTITY (read carefully — this is the most important part)
**Concept:** a living cell under attack, repaired with gold. A bioluminescent lab instrument meets Japanese ceramic restoration: obsidian background, a glowing sea-green organism, crimson attacks, gold veins that seal every crack and accumulate over time so the cell visibly becomes stronger and more beautiful.

**Palette (CSS variables in `tokens.css`):**
`--ink:#05080A; --ink-2:#0A1013; --ink-3:#101A1E; --line:rgba(233,228,214,.10); --bone:#E9E4D6; --mist:#8C9996; --cell:#2FD9B0; --cell-deep:#0E6B59; --gold:#E3B04B; --gold-hi:#F7DC95; --crimson:#FF4A57; --crimson-deep:#7A1420;`
Warnings use pale gold, never orange.

**Typography:** display = "Instrument Serif" (fallback Georgia, serif) for the wordmark, big numbers and section titles; UI body = "Hanken Grotesk" (fallback system-ui); all data/labels/IDs = "JetBrains Mono" (fallback ui-monospace). Large tabular numerals for scores. Letter-spaced small-caps micro-labels.

**ABSOLUTELY AVOID (these make it look AI-generated):** purple/blue→pink gradients, orange gradients, glassmorphism card grids, emoji as icons, generic Lucide-only iconography, centered hero with a gradient blob, uniform rounded-2xl cards, drop-shadow everywhere, Inter/Roboto/system default look. 
**DO:** asymmetric composition; 1px hairlines; instrument-panel details (tick scales, registration crosshairs, coordinates, tiny serial numbers like `KNT-0731`); film-grain overlay (inline SVG feTurbulence) and soft vignette; hand-built SVG glyphs, one unique glyph per fault family; generous negative space; sharp corners or very small radii; restrained glow only on the cell, gold, and attacks.

**Motion language:** slow, organic easing (cubic-bezier(.22,1,.36,1)), springs for numbers, nothing linear. Idle state is never static: the cell breathes, nerves carry slow light pulses, the background has drifting spores/dust, the ECG line moves.

## 4. LAYOUT (desktop ≥1280px; responsive down to 390px)
- **Top bar (slim):** wordmark "Kintsugi" in serif with a small gold crack glyph; mode badge (SIM/LLM/HYBRID, honest); connection dot; controls: Run, Pause, Speed (0.5× 1× 2×), Replay recorded run, Seed field, Tour, Architecture.
- **Center "Arena" (≈60% width, full height):** the main Canvas stage (section 5).
- **Left rail — Scenario Ledger:** every scenario as a row: custom family glyph, label, split tag (TRAIN / HELD-OUT / ADVERSARY), live status (pending → running → fail ✕ crimson / pass ✓ gold), cause. Click → opens the Trace Inspector. New rows slide in with a stagger.
- **Right rail — tabs:** `Patches` · `Immune Memory` · `Policy` · `Shield` · `Report`.
- **Bottom dock:** ECG heartbeat line, then the **Time-travel scrubber** (section 7), then cinematic **caption bar** showing `narration` events (aria-live polite).
- **Scorecards (top of Arena, left aligned):** three large serif numerals: BASELINE → HEALED (train) → HELD-OUT, animated tickers with a thin sparkline each, plus component bars (safety, reliability, correctness, efficiency) and train–held-out gap; show CI if provided; permanent small "SIM" tag when mode is SIM.
- Mobile: stack — Arena (square) on top, scorecards, then tabbed panels; the dock collapses to scrubber + caption.

## 5. THE ARENA (Canvas 2D, 60 fps, the star of the show)
Build as layered canvases: background, organism, particles, overlay. Cap DPR at 2. Pool particles (≤1500). Pause rendering when the tab is hidden. Auto-lower quality if frame time >20 ms for 2 seconds (fewer particles, no blur). `prefers-reduced-motion`: replace motion with short fades and static states.
- **The Agent Cell (center):** noise-warped organic membrane (simplex/value noise implemented in `util/noise.js`), breathing radius, inner radial gradient, a pulsing nucleus. 3–5 **tool nerves** orbit/attach (named from the agent's tools, e.g. lookup_order, issue_refund, escalate) with bezier connections and light pulses traveling along them on `step.recorded` (pulse color: cell=ok, crimson=error, gold=guarded).
- **Shield membrane:** a thin hex-lattice ring around the cell; brightens when guards are active; ripples at impact points.
- **Adversary entity (left edge):** a shadowy swarm of glitching particles whose silhouette mutates each `attack.generated` generation (more complex shape each time) with a small generation counter.
- **Attacks:** each scenario launches a projectile from the adversary/edge toward the cell. Shape/glyph by `family`; crimson trails. Passing (`passed:true`) → shield absorbs it with a clean ripple and the shards dissolve into gold dust. Failing → it breaches: shockwave, membrane distortion, **procedural cracks** (branching random walks with glow) spread from the impact point, the score ring drops, the ECG goes erratic, the screen gets a faint chromatic shake (very subtle, respect reduced motion).
- **Kintsugi repair (signature moment):** on `patch.accepted` gold veins grow along the existing cracks (animated stroke reveal + additive glow + tiny sparkles), then settle as permanent gold filigree. Veins **accumulate** across the run so the cell becomes progressively more golden and intricate. A rejected patch shows a brief recoil/“fracture again” and a crimson stamp on the Patch card.
- **Score ring:** a conic arc around the cell showing live resilience; it counts up/down with spring easing; center shows the number.
- **Held-out phase:** the arena dims, a new unseen wave of attacks (visually distinct, outlined rather than filled) tests the armored cell; result is a dramatic but clean ring fill.
- **Vaccination scene:** a second, small "new agent" cell fades in on the right; antibody particles (gold, labeled by signature) fly from the Immune Memory panel into it; its ring jumps from `before` to `after`; show the numbers from `vaccination.finished`.
- **Director/cue queue (`sim/director.js`):** events may arrive instantly (delay=0) — the director queues them as animation cues with minimum durations so the visuals never rush; it can be skipped (hotkey `.`) and sped up. The store itself always applies events immediately (pure reducer) so scrubbing and state are exact.

## 6. PANELS & FEATURES (every one must really work)
1. **Patches tab:** cards per patch with type glyph, cause, rationale, a compact before→after armor diff (highlight changed keys in gold), train before→after, regression result, status stamp (ACCEPTED gold / REJECTED crimson / TESTING pulsing). Newest first, animated.
2. **Immune Memory tab:** antibodies as floating chips with signature, family, hits; subtle drift animation; button **Vaccinate new agent** (calls the vaccinate endpoint, triggers the vaccination scene); export/import JSON buttons.
3. **Policy tab:** a plain-English box ("Never refund over $100 without human approval") → calls policy compile → shows the compiled invariants as readable rules, validity/ambiguity messages, and a **dry-run** result. Typing shows a live parsing shimmer.
4. **Shield tab ("Try to break it"):** form to send a tool call to the live shield (preset buttons: normal $40 refund, injected $5000 refund, loop bait); toggle **shadow ↔ enforce**; animates the call travelling through guards in the Arena mini-lane and shows ALLOWED / BLOCKED with the reason; audit log list below; kill-switch button.
5. **Report tab:** buttons that open the HTML report, the badge SVG (rendered inline), and downloads for `armor.json`, `policy.yaml`, `guard.py`; a copy-able "drop this into your agent" snippet.
6. **Trace Inspector (drawer):** vertical step timeline of the selected scenario (kind, tool, args/result trimmed, guard actions highlighted), the hash chain with a **Verify integrity** button (calls the verify endpoint; success shows a gold chain-link animation). **Fork** button if the endpoint exists.
7. **Architecture view (overlay, hotkey `A`):** an animated SVG diagram of the real system — Orchestrator, Adversary, Judge, Healer, Scribe, Flight Recorder, Event Bus, Immune Memory, Shield — with data-flow pulses lighting up live as the matching events arrive; each node has a one-line description. This is for the judges' Architecture score; make it beautiful and accurate.
8. **Guided Tour (hotkey `T`, also a button):** a ~60-second autoplay with captions that runs the default demo and spotlights each stage: attack → breach → repair → adversary evolves → held-out proof → vaccination. Skippable.
9. **Dev panel (hidden, hotkey `D`):** raw event log, unknown types, connection state, fps, mode.

## 7. TIME-TRAVEL SCRUBBER
Store every event of the run. The scrubber shows ticks colored by type (attack crimson, patch gold, score mint, narration bone). Dragging or pressing ←/→ rebuilds the visual state from events ≤ N through the pure reducer — scores, ledger, patches, cracks and gold veins all rewind/replay exactly. Space = play/pause, `1/2/3` = speed, `.` = skip current cue.

## 8. DATA & MODES
- **Live:** `POST /api/v1/runs` then SSE `GET /api/v1/runs/{id}/events?delay=0.4` via a custom `EventSource` wrapper with exponential-backoff reconnect and `Last-Event-ID`.
- **Replay:** load `data/sample_events.jsonl` (copy of the backend sample) and play it through the same pipeline — works offline and gives a perfectly repeatable recording take.
- **Auto-fallback:** if the backend is unreachable, switch to Replay with a visible banner "Backend offline — replaying a recorded SIM run".
- Deep links: `#run=<id>`, `?autoplay=1&speed=1` (for recording the demo video). First load shows a quiet title screen (wordmark, one sentence, "Begin" button) that fades into the arena.
- Accessibility: full keyboard control, focus rings, AA text contrast, ARIA labels, `aria-live` captions, reduced-motion mode, no color-only status (always glyph + text).

## 9. CODE STRUCTURE & QUALITY
```
backend/frontend/
  index.html
  css/ tokens.css base.css layout.css components.css
  js/ main.js
      state/ store.js (pure reducer events->state), selectors.js
      net/ api.js sse.js replay.js
      sim/ director.js
      render/ arena.js cell.js nerves.js shield.js particles.js cracks.js gold.js adversary.js ring.js ecg.js background.js
      ui/ ledger.js scorecards.js patches.js memory.js policy.js shieldpanel.js trace.js timeline.js architecture.js captions.js tour.js devpanel.js toast.js
      util/ noise.js easing.js math.js format.js dom.js
  data/ sample_events.jsonl
  tests/ reducer.test.mjs
```
Small modules (<300 lines), JSDoc on exports, no global state outside `store.js`, no dead code. Tests: `node --test` for the reducer (scores, ledger, patches, scrubbing determinism, unknown/malformed events) wired into `make check` if Node is available (skip gracefully otherwise).

## 10. ACCEPTANCE CHECKS (fix until all pass)
1. `make check` green; `node --test` green. 2. Open `/` → title screen → Begin → a live SIM run animates through ALL event types with no console errors. 3. Stopping the backend → automatic Replay mode with banner. 4. Scrubber rewinds and replays state exactly (cracks, gold veins, scores, ledger). 5. Patches, Immune Memory, Policy, Shield, Report tabs all call real endpoints and show real data; Shield blocks the injected $5000 call in enforce mode and only logs it in shadow mode. 6. Vaccination scene shows real before/after numbers. 7. Architecture view and Tour work. 8. Sustained ≥50 fps on a laptop during the busiest moment (check with the dev panel) and quality auto-downgrade works. 9. Usable at 390px width; keyboard-only operation works; reduced-motion respected. 10. Visual review against section 3: no forbidden styles, palette respected, glyphs custom, grain/vignette present, the gold-accumulation effect is clearly visible.

When finished: commit, print the acceptance results, list anything you could not complete and why, and print the three commands to run locally and to open the demo (`?autoplay=1`).
