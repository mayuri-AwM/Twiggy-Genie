# PostgreSQL setup and verification

The backend uses SQLAlchemy with psycopg. `DATABASE_URL` is read from `backend/.env`. Both `postgresql://` and `postgresql+psycopg://` are accepted. Neon SSL options are preserved. Credentials stay in the backend. Connections use a timeout and validate pooled connections before reuse.

Run these commands from `backend`:

```powershell
.\.venv\Scripts\python.exe -m scripts.database check
.\.venv\Scripts\python.exe -m scripts.database migrate
.\.venv\Scripts\python.exe -m scripts.database seed
.\.venv\Scripts\python.exe -m scripts.database verify
```

## Migrations

Migrations are tracked by name and checksum in `schema_migrations`. Each command runs in a transaction. Add a new numbered SQL migration when changing the schema; applied migrations must stay unchanged. There is no automatic migration on API startup locally (`render.yaml` runs `migrate` on Render startup).

| File | Purpose |
|---|---|
| `001_initial.sql` | Catalogue (`restaurants`, `dishes`), `carts`, `cart_items`, `order_previews`, `orders`, `order_items`, `conversations`, `messages` |
| `002_allow_zero_spice.sql` | Relaxes `spice_level` check constraint to `0–5` to match actual dataset values |
| `003_auth.sql` | `users`, `profiles`, profile versioning, `auth_rate_limits` |
| `004_chat_turn.sql` | Conversation `turn_id`, `busy_until` lease, `pending_preview_id`, message `events` JSONB |
| `005_image_cache.sql` | `dish_images` persistent cache for Unsplash thumbnail URLs |
| `006_order_preferences.sql` | `carts.preferences_set` and `carts.order_diet` columns |
| `007_require_order_preferences.sql` | `profiles.order_preferences_required` flag for registered account users |

## Seed & Verification Rules

- `seed` reads the original JSON files, validates counts and IDs (`120` restaurants, `3,000` dishes, `40` intents), and upserts by original ID. It preserves all catalogue values, including restaurant descriptions (stored as untrusted data and excluded from agent/tool outputs). A repeated seed restores source catalogue values without resetting users or orders.
- `verify` compares every stored catalogue value against the JSON source.
- Money uses integer rupees matching the official dataset. PostgreSQL JSONB holds allergens, snapshots, and tool events. UUIDs identify users, carts, previews, orders, and conversations.
- SQLAlchemy ORM classes are reflected via `app.models.load_models(engine)`.

## Database Integration Tests

Set `RUN_DB_TESTS=1` and run `pytest -v` from `backend/`. Application integration tests wrap temporary rows in an outer transaction and roll them back after each test.

## Recorded Verification

- Neon connection and all 7 migrations (`001`–`007`) succeeded.
- Seed verification passed: `120` restaurants, `3,000` dishes, `R001` retains `25` dishes including `D0001`, `9` closed restaurants, and `40` intents.
- The source README describes spice levels `1–5`, while actual dataset values span `0–5` (preserved by migration `002`).
