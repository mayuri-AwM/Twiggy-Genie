ALTER TABLE conversations ADD COLUMN turn_id uuid, ADD COLUMN busy_until timestamptz;
