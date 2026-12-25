ALTER TABLE conversations ADD COLUMN IF NOT EXISTS pending_cancel_id uuid;
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS cancel_until timestamptz;
CREATE TABLE IF NOT EXISTS revoked_sessions (
    digest text PRIMARY KEY,
    expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS revoked_sessions_expiry ON revoked_sessions(expires_at);
