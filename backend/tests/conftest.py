from contextlib import contextmanager
import os
import pytest
from app import auth_api
from app.db import get_engine

@pytest.fixture
def isolated(monkeypatch):
    if os.environ.get("RUN_DB_TESTS") != "1":
        pytest.skip("Enable RUN_DB_TESTS for Neon integration tests.")
    monkeypatch.setenv("EVAL_API_KEY", "test-evaluator-key-only-" * 2)
    db = get_engine()
    with db.connect() as conn:
        outer = conn.begin()

        class Sandbox:
            @contextmanager
            def begin(self):
                with conn.begin_nested():
                    yield conn

            @contextmanager
            def connect(self):
                yield conn

        monkeypatch.setattr(auth_api, "engine", Sandbox)
        try:
            yield conn
        finally:
            outer.rollback()
    db.dispose()
