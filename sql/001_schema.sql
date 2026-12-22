-- AntBox FDE Deployment Desk - Core PostgreSQL 16 Schema

CREATE TABLE IF NOT EXISTS raw_events (
    idempotency_key      TEXT PRIMARY KEY,
    event_id             TEXT NOT NULL,
    schema_version       TEXT NOT NULL CHECK (schema_version IN ('v1', 'v2')),
    raw_event_type       TEXT NOT NULL,
    canonical_event_type TEXT NOT NULL,
    candidate_id         TEXT NOT NULL,
    account              TEXT CHECK (account IS NULL OR account IN ('ALPHA', 'BETA', 'GAMMA')),
    requirement_id       TEXT,
    occurred_at          TIMESTAMPTZ NOT NULL,
    slot_start           TIMESTAMPTZ,
    slot_timezone        TEXT,
    rescheduled          BOOLEAN NOT NULL DEFAULT FALSE,
    deployment_id        TEXT,
    start_date           DATE,
    end_date             DATE,
    sprint_score         INTEGER,
    raw_payload          JSONB NOT NULL,
    ingested_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_raw_events_type_req ON raw_events (canonical_event_type, requirement_id);
CREATE INDEX IF NOT EXISTS idx_raw_events_cand_req ON raw_events (candidate_id, requirement_id, occurred_at DESC);
CREATE INDEX IF NOT EXISTS idx_raw_events_acct_occ ON raw_events (account, occurred_at);
CREATE INDEX IF NOT EXISTS idx_raw_events_dep_id ON raw_events (deployment_id) WHERE deployment_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS dead_letter_events (
    id                      BIGSERIAL PRIMARY KEY,
    idempotency_hash        TEXT UNIQUE,
    received_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    raw_payload             TEXT NOT NULL,
    error_reason            TEXT NOT NULL,
    schema_version_detected TEXT,
    event_id_detected       TEXT,
    source_file             TEXT
);

CREATE TABLE IF NOT EXISTS candidate_state (
    candidate_id      TEXT NOT NULL,
    account_scope     TEXT NOT NULL,
    requirement_scope TEXT NOT NULL,
    account           TEXT,
    requirement_id    TEXT,
    current_stage     TEXT NOT NULL,
    stage_rank        INTEGER NOT NULL,
    stage_occurred_at TIMESTAMPTZ NOT NULL,
    last_event_id     TEXT NOT NULL,
    last_event_at     TIMESTAMPTZ NOT NULL,
    sprint_score      INTEGER,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (candidate_id, account_scope, requirement_scope)
);

CREATE INDEX IF NOT EXISTS idx_candidate_state_acct_stage ON candidate_state (account, current_stage);
CREATE INDEX IF NOT EXISTS idx_candidate_state_stage_time ON candidate_state (current_stage, stage_occurred_at);

CREATE TABLE IF NOT EXISTS requirements (
    requirement_id TEXT PRIMARY KEY,
    account        TEXT NOT NULL CHECK (account IN ('ALPHA', 'BETA', 'GAMMA')),
    role           TEXT NOT NULL,
    headcount      INTEGER NOT NULL,
    min_cgpa       NUMERIC(4,2) NOT NULL,
    raised_at      TIMESTAMPTZ NOT NULL,
    status         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS deployments_snapshot (
    deployment_id TEXT PRIMARY KEY,
    candidate_id  TEXT NOT NULL,
    account       TEXT NOT NULL CHECK (account IN ('ALPHA', 'BETA', 'GAMMA')),
    role          TEXT,
    start_date    DATE NOT NULL,
    end_date      DATE,
    sprint_score  INTEGER
);

CREATE INDEX IF NOT EXISTS idx_dep_snap_cand ON deployments_snapshot (candidate_id);
CREATE INDEX IF NOT EXISTS idx_dep_snap_acct_start ON deployments_snapshot (account, start_date);

CREATE TABLE IF NOT EXISTS messages (
    message_id         TEXT PRIMARY KEY,
    channel            TEXT NOT NULL,
    recipient_type     TEXT NOT NULL,
    recipient_id       TEXT NOT NULL,
    account            TEXT NOT NULL,
    requirement_id     TEXT,
    template           TEXT NOT NULL,
    sent_at            TIMESTAMPTZ NOT NULL,
    recipient_timezone TEXT NOT NULL,
    delivery_status    TEXT NOT NULL,
    error              TEXT
);

CREATE INDEX IF NOT EXISTS idx_messages_acct_sent ON messages (account, sent_at);
CREATE INDEX IF NOT EXISTS idx_messages_status ON messages (delivery_status);

CREATE TABLE IF NOT EXISTS agent_traces (
    run_id         TEXT PRIMARY KEY,
    started_at     TIMESTAMPTZ NOT NULL,
    account        TEXT NOT NULL,
    requirement_id TEXT NOT NULL,
    model          TEXT NOT NULL,
    input_json     JSONB NOT NULL,
    tool_calls     JSONB NOT NULL,
    final_output   JSONB NOT NULL,
    latency_ms     INTEGER NOT NULL,
    tokens_json    JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_agent_traces_acct_started ON agent_traces (account, started_at);
CREATE INDEX IF NOT EXISTS idx_agent_traces_req ON agent_traces (requirement_id);
