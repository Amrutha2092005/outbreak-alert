PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS districts (
    id     INTEGER PRIMARY KEY,
    name   TEXT NOT NULL,
    state  TEXT NOT NULL,
    UNIQUE (name, state)
);

CREATE TABLE IF NOT EXISTS residents (
    id             INTEGER PRIMARY KEY,
    name           TEXT NOT NULL,
    email          TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash  TEXT NOT NULL,
    created_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS admins (
    id             INTEGER PRIMARY KEY,
    username       TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash  TEXT NOT NULL
);

-- A resident can follow more than one district.
CREATE TABLE IF NOT EXISTS subscriptions (
    resident_id  INTEGER NOT NULL REFERENCES residents(id) ON DELETE CASCADE,
    district_id  INTEGER NOT NULL REFERENCES districts(id) ON DELETE CASCADE,
    created_at   TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (resident_id, district_id)
);
CREATE INDEX IF NOT EXISTS idx_subscriptions_district ON subscriptions(district_id);

CREATE TABLE IF NOT EXISTS notices (
    id           INTEGER PRIMARY KEY,
    district_id  INTEGER NOT NULL REFERENCES districts(id),
    title        TEXT NOT NULL,
    body         TEXT NOT NULL,
    severity     TEXT NOT NULL CHECK (severity IN ('advisory', 'warning', 'emergency')),
    notice_date  TEXT NOT NULL,                      -- the date the notice applies from (YYYY-MM-DD)
    created_by   INTEGER REFERENCES admins(id),
    created_at   TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_notices_district ON notices(district_id);

-- One row per (notice, resident). The UNIQUE constraint is what makes
-- delivery idempotent: re-running a delivery can never create a duplicate.
CREATE TABLE IF NOT EXISTS alerts (
    id            INTEGER PRIMARY KEY,
    notice_id     INTEGER NOT NULL REFERENCES notices(id) ON DELETE CASCADE,
    resident_id   INTEGER NOT NULL REFERENCES residents(id) ON DELETE CASCADE,
    delivered_at  TEXT NOT NULL DEFAULT (datetime('now')),
    read_at       TEXT,
    UNIQUE (notice_id, resident_id)
);
CREATE INDEX IF NOT EXISTS idx_alerts_resident ON alerts(resident_id);
