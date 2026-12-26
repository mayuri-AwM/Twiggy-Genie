ALTER TABLE users ADD COLUMN google_sub text UNIQUE;
ALTER TABLE users DROP CONSTRAINT users_identity_check;
ALTER TABLE users ADD CONSTRAINT users_identity_check CHECK (
    is_eval_user OR clerk_id IS NOT NULL OR google_sub IS NOT NULL OR (email IS NOT NULL AND password_hash IS NOT NULL)
);
