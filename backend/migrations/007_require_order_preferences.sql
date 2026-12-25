ALTER TABLE profiles ADD COLUMN order_preferences_required boolean NOT NULL DEFAULT false;
UPDATE profiles SET order_preferences_required=true
WHERE user_id IN (SELECT id FROM users WHERE NOT is_eval_user);
