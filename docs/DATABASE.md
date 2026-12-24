# PostgreSQL setup and verification

The backend uses SQLAlchemy with psycopg. DATABASE_URL is read from backend/.env. Both postgresql:// and postgresql+psycopg:// are accepted. Neon SSL options are preserved. Credentials stay in the backend. Connections use a timeout and validate pooled connections before reuse.

Run these commands from backend.

```powershell
.\.venv\Scripts\python.exe -m scripts.database check
.\.venv\Scripts\python.exe -m scripts.database migrate
.\.venv\Scripts\python.exe -m scripts.database seed
.\.venv\Scripts\python.exe -m scripts.database verify
```

Migrations are tracked by name and checksum in schema_migrations. Each command uses a transaction. Add a new numbered SQL migration when changing the schema. Applied migrations must stay unchanged. There is no automatic migration on API startup.

The seed command reads the original JSON files, validates counts and IDs and upserts by original ID. It preserves all catalogue values, including descriptions which are untrusted data. A repeated seed restores source catalogue values. It does not reset users or orders. Verification compares every stored catalogue value to the JSON source. The intent file stays unchanged.

Money uses integer rupees, matching the official dataset. PostgreSQL JSONB holds allergens and snapshots. UUIDs identify application entities. Foreign keys and quantity checks protect relationships. Order services must still enforce ownership, profile constraints, cart version and confirmation consumption inside transactions.

SQLAlchemy ORM classes are available through app.models.load_models(engine). These reflect the migration schema once at application initialization. Use the returned classes with SQLAlchemy sessions.

To run the optional database check, set RUN_DB_TESTS=1 and run pytest. Temporary application rows created by this test are rolled back.

## Recorded Step 1 verification

Neon connection and both migrations succeeded. Two successive seed runs each verified 120 restaurants and 3000 dishes against every original field and ID. R001 retains its 25 dishes including D0001. The dataset has 9 closed restaurants and 40 intents.

The source README describes spice levels 1–5, but actual values span 0–5. Migration 002 preserves level 0. A failed first seed rolled back before retrying with the corrected constraint.
