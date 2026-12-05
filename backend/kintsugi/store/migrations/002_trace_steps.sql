CREATE TABLE IF NOT EXISTS trace_steps (
    trace_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    idx INTEGER NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY(trace_id, idx)
);
