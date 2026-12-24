"""Database connections are created explicitly, never during module import."""
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.config import Settings


def get_engine():
    configured = Settings().database_url
    if configured is None or not configured.get_secret_value().strip():
        raise RuntimeError("DATABASE_URL is required for database commands.")
    url = make_url(configured.get_secret_value().strip())
    if url.drivername not in ("postgres", "postgresql", "postgresql+psycopg"):
        raise RuntimeError("DATABASE_URL must identify a PostgreSQL database.")
    url = url.set(drivername="postgresql+psycopg")
    return create_engine(
        url, pool_pre_ping=True, pool_recycle=300, hide_parameters=True,
        connect_args={"connect_timeout": 15},
    )
