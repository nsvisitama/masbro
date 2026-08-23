-- tablet_ai.db schema — see docs/PRD.md §12 for the table list this
-- implements. All tables are append-only from the API's perspective; writes
-- happen only through logging_service.py, never from arbitrary caller input
-- (docs/PRD.md §14 Database Security).

CREATE TABLE IF NOT EXISTS device_metrics (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ts              TEXT NOT NULL,           -- ISO8601 UTC
    battery_pct     REAL,
    storage_free_mb REAL,
    storage_total_mb REAL,
    network_state   TEXT,                    -- e.g. "wifi", "offline"
    wifi_connected  INTEGER                   -- 0/1
);
CREATE INDEX IF NOT EXISTS idx_device_metrics_ts ON device_metrics(ts);

CREATE TABLE IF NOT EXISTS server_metrics (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ts              TEXT NOT NULL,
    cpu_pct         REAL,
    ram_used_mb     REAL,
    ram_available_mb REAL,
    ai_ram_mb       REAL,                    -- null until M4 wires up llama-server
    uptime_s        REAL
);
CREATE INDEX IF NOT EXISTS idx_server_metrics_ts ON server_metrics(ts);

CREATE TABLE IF NOT EXISTS applications (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    key             TEXT NOT NULL UNIQUE,     -- registry key, e.g. "brave"
    package         TEXT NOT NULL,
    display_name    TEXT,
    capabilities_json TEXT NOT NULL           -- JSON array, mirrors config/app_registry.json
);

CREATE TABLE IF NOT EXISTS application_activity (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ts              TEXT NOT NULL,
    app_key         TEXT NOT NULL,
    action          TEXT NOT NULL,            -- e.g. "open", "search"
    result_status   TEXT NOT NULL             -- "ok" | "error" | "degraded"
);
CREATE INDEX IF NOT EXISTS idx_application_activity_ts ON application_activity(ts);

CREATE TABLE IF NOT EXISTS commands (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ts              TEXT NOT NULL,
    source          TEXT NOT NULL,            -- "text" | "voice"
    raw_text        TEXT NOT NULL,
    parsed_action_json TEXT,                  -- null if rule parser couldn't match (needs AI / M4)
    status          TEXT NOT NULL             -- "matched" | "unmatched" | "error"
);
CREATE INDEX IF NOT EXISTS idx_commands_ts ON commands(ts);

CREATE TABLE IF NOT EXISTS action_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ts              TEXT NOT NULL,
    action          TEXT NOT NULL,
    params_json     TEXT,
    policy_result   TEXT NOT NULL,            -- "allowed" | "denied" | "requires_confirmation"
    result_status   TEXT NOT NULL,            -- "ok" | "error" | "degraded"
    duration_ms     REAL,
    error_code      TEXT
);
CREATE INDEX IF NOT EXISTS idx_action_logs_ts ON action_logs(ts);

-- ai_sessions / ai_messages are schema-only until M4 (AI Assistant) exists —
-- created now so the schema is stable and M4 doesn't need a migration.
CREATE TABLE IF NOT EXISTS ai_sessions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at      TEXT NOT NULL,
    ended_at        TEXT,
    model           TEXT,
    context_size    INTEGER
);

CREATE TABLE IF NOT EXISTS ai_messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      INTEGER NOT NULL REFERENCES ai_sessions(id),
    ts              TEXT NOT NULL,
    role            TEXT NOT NULL,            -- "user" | "assistant"
    content         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS system_events (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ts              TEXT NOT NULL,
    level           TEXT NOT NULL,            -- "info" | "warning" | "error"
    category        TEXT NOT NULL,            -- e.g. "memory_guard", "bridge", "startup"
    message         TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_system_events_ts ON system_events(ts);
CREATE INDEX IF NOT EXISTS idx_system_events_level ON system_events(level);

CREATE TABLE IF NOT EXISTS settings (
    key             TEXT PRIMARY KEY,
    value           TEXT
);
