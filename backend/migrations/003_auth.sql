ALTER TABLE profiles ALTER COLUMN default_budget TYPE numeric(12,2);
CREATE TABLE auth_rate_limits (
    bucket text PRIMARY KEY,
    attempts integer NOT NULL,
    resets_at timestamptz NOT NULL
);
CREATE INDEX auth_rate_limits_expiry ON auth_rate_limits(resets_at);
