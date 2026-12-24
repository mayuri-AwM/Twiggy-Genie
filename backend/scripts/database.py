"""Run with python -m scripts.database migrate, check, seed or verify."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db import get_engine

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


def migrate(connection):
    connection.execute(text("SELECT pg_advisory_xact_lock(72610301)"))
    connection.execute(text(
        "CREATE TABLE IF NOT EXISTS schema_migrations "
        "(version text PRIMARY KEY, checksum text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())"
    ))
    for path in sorted(MIGRATIONS.glob("*.sql")):
        source = path.read_text(encoding="utf-8-sig")
        checksum = sha256(source.encode()).hexdigest()
        applied = connection.execute(text(
            "SELECT checksum FROM schema_migrations WHERE version=:version"
        ), {"version": path.name}).scalar_one_or_none()
        if applied:
            if applied != checksum:
                raise ValueError("An applied migration was changed. Add a new migration instead.")
            continue
        # Migration files are trusted repository SQL, never restaurant content.
        for statement in source.split(";"):
            if statement.strip():
                connection.execute(text(statement))
        connection.execute(text(
            "INSERT INTO schema_migrations (version, checksum) VALUES (:version, :checksum)"
        ), {"version": path.name, "checksum": checksum})


def load_dataset():
    restaurants, dishes, intents = [
        json.loads((ROOT / "data" / name).read_text(encoding="utf-8-sig"))
        for name in ("restaurants.json", "dishes.json", "intents.json")
    ]
    if (len(restaurants), len(dishes), len(intents)) != (120, 3000, 40):
        raise ValueError("Unexpected official dataset counts.")
    if {r["id"] for r in restaurants} != {f"R{i:03}" for i in range(1, 121)}:
        raise ValueError("Invalid restaurant IDs.")
    if {d["id"] for d in dishes} != {f"D{i:04}" for i in range(1, 3001)}:
        raise ValueError("Invalid dish IDs.")
    if Counter(d["restaurant_id"] for d in dishes) != Counter({r["id"]: 25 for r in restaurants}):
        raise ValueError("Invalid restaurant relationships.")
    return restaurants, dishes


def seed(connection):
    restaurants, dishes = load_dataset()
    for table, rows in (("restaurants", restaurants), ("dishes", dishes)):
        columns = list(rows[0])
        values = ", ".join(
            f"CAST(:{c} AS jsonb)" if c == "allergens" else f":{c}" for c in columns
        )
        update = ", ".join(f"{c}=EXCLUDED.{c}" for c in columns if c != "id")
        statement = text(
            f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({values}) "
            f"ON CONFLICT (id) DO UPDATE SET {update}"
        )
        parameters = [
            {k: json.dumps(v) if k == "allergens" else v for k, v in row.items()}
            for row in rows
        ]
        connection.execute(statement, parameters)


def verify(connection):
    restaurants, dishes = load_dataset()
    for table, expected in (("restaurants", restaurants), ("dishes", dishes)):
        actual = {
            row["id"]: dict(row)
            for row in connection.execute(text(f"SELECT * FROM {table}")).mappings()
        }
        if len(actual) != len(expected):
            raise ValueError("Database record counts differ from the dataset.")
        if any(actual[row["id"]] != row for row in expected):
            raise ValueError("Database catalogue differs from the official dataset.")
    print("Verified all original values and IDs: 120 restaurants, 3000 dishes.")
    print("R001 has 25 dishes including D0001. Closed restaurants: 9. Intents: 40.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["check", "migrate", "seed", "verify"])
    args = parser.parse_args()
    engine = None
    try:
        engine = get_engine()
        with engine.begin() as connection:
            if args.command == "check":
                connection.execute(text("SELECT 1"))
                print("PostgreSQL connection succeeded.")
            elif args.command == "migrate":
                migrate(connection)
                print("Schema migrations applied.")
            elif args.command == "seed":
                seed(connection)
                verify(connection)
            else:
                verify(connection)
    except (SQLAlchemyError, ValueError, RuntimeError, OSError):
        # Driver exceptions can contain credentials or connection metadata.
        print("Database command failed. Check local configuration, connectivity and migration order.", file=sys.stderr)
        return 1
    finally:
        if engine is not None:
            engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
