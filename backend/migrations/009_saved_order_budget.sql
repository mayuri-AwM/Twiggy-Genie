-- A tighter cap on one cart must not replace the user's chosen budget.
ALTER TABLE carts ADD COLUMN saved_budget integer CHECK (saved_budget >= 0);
UPDATE carts SET saved_budget = explicit_budget WHERE preferences_set;
