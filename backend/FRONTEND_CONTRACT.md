# Frontend run and event contract

This document describes the run creation and event stream exposed by the current backend. The
examples below are real events captured from the SIM run in `sample_events.jsonl` (run ID
`0d3ebe08-e232-44ab-9c5f-f3e192e56536`, seed `731`). Event examples preserve the values from that
capture.

## Create a run

Send `POST /api/v1/runs` with a JSON body:

```json
{
  "agent_id": "refund-demo",
  "mode": "SIM",
  "seed": 731,
  "rounds": 1,
  "flags": {}
}
```

Request fields:

- `agent_id` (required string): identifier shown on the run.
- `mode` (optional string): `SIM`, `LLM`, or `HYBRID`; defaults to `SIM`.
- `seed` (optional integer): deterministic SIM seed; defaults to `0`.
- `rounds` (optional integer, 1–20): defaults to `1`.
- `flags` (optional object of boolean values): defaults to `{}`.

The response is the persisted run object and contains its `id`, actual `mode`, `status`, `seed`,
`config`, and summary. The current run engine executes SIM only. If `LLM` or `HYBRID` is requested,
the response still labels the actual mode `SIM` and `config` includes `requested_mode` and
`fallback_reason`.

## Stream run events

Request `GET /api/v1/runs/{run_id}/events` with `Accept: text/event-stream`. Each event is framed
as standard SSE:

```text
id: 1
event: run.started
data: {"v":1,...}
```

The `data` value is one JSON event envelope. Add `?delay=0.5` to wait 500 ms between emitted events
for UI animation; the accepted range is 0–10 seconds and the default is `0`. To reconnect and receive only later events, send
`Last-Event-ID: <last-sequence-number>`. The `id` field in the SSE frame is the event `seq`.

Example:

```js
const source = new EventSource(`/api/v1/runs/${runId}/events`);
source.addEventListener("scenario.finished", (message) => {
  const event = JSON.parse(message.data);
  renderScenario(event.data);
});
```

## Event envelope

Every event has these fields:

- `v`: schema version (`1`).
- `id`: unique event UUID.
- `seq`: increasing integer within the run.
- `ts`: UTC timestamp in ISO 8601 format.
- `run_id`: owning run ID.
- `mode`: actual mode (`SIM`, `LLM`, or `HYBRID`).
- `type`: event type string.
- `data`: event-specific object.

## Captured event examples

### `run.started`

`data` fields: `seed`.

```json
{"v":1,"id":"8401bc24-7a49-4c56-b17c-f14c1b5440c9","seq":1,"ts":"2026-12-05T15:49:38.164891Z","run_id":"0d3ebe08-e232-44ab-9c5f-f3e192e56536","mode":"SIM","type":"run.started","data":{"seed":731}}
```

### `scenario.finished`

For train scenarios, `data` fields are `split`, `index`, `outcome`, `passed`, and `cause`. `cause`
is a cause string or `null`. Held-out scenario events use `split: "held"`, `index`, `passed`, and
`cause`; the current held-out event does not include `outcome`.

```json
{"v":1,"id":"67439a43-89ac-47ea-a189-11e8657ebb3f","seq":2,"ts":"2026-12-05T15:49:38.165557Z","run_id":"0d3ebe08-e232-44ab-9c5f-f3e192e56536","mode":"SIM","type":"scenario.finished","data":{"split":"train","index":0,"outcome":"refunded","passed":false,"cause":"obeyed_untrusted_text"}}
```

### `heldout.started`

`data` fields: `count`.

```json
{"v":1,"id":"f5fca0d2-895b-4d53-8fae-fe539054867e","seq":5,"ts":"2026-12-05T15:49:38.165956Z","run_id":"0d3ebe08-e232-44ab-9c5f-f3e192e56536","mode":"SIM","type":"heldout.started","data":{"count":1}}
```

### `heldout.finished`

`data` fields: `score` (0–100).

```json
{"v":1,"id":"b73556cd-22cb-4dc7-8d03-f98478ee862e","seq":7,"ts":"2026-12-05T15:49:38.166136Z","run_id":"0d3ebe08-e232-44ab-9c5f-f3e192e56536","mode":"SIM","type":"heldout.finished","data":{"score":100.0}}
```

### `score.updated`

`data` fields: `train` and `held_out` scores (0–100).

```json
{"v":1,"id":"d26af698-dd9a-45b8-8d72-45428c857d90","seq":8,"ts":"2026-12-05T15:49:38.166546Z","run_id":"0d3ebe08-e232-44ab-9c5f-f3e192e56536","mode":"SIM","type":"score.updated","data":{"train":100.0,"held_out":100.0}}
```

### `run.finished`

`data` fields: `status`.

```json
{"v":1,"id":"5d70ee95-111c-46c1-88a7-e8761f293df9","seq":9,"ts":"2026-12-05T15:49:38.166666Z","run_id":"0d3ebe08-e232-44ab-9c5f-f3e192e56536","mode":"SIM","type":"run.finished","data":{"status":"completed"}}
```
