from contextlib import contextmanager
import os
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import auth_api
from app.db import get_engine
from app.main import app
from app.security import create_token, passwords, signing_key

BASE = {"diet": "veg", "city": "Pune", "allergens": ["Peanuts"], "budget": 500}
CLIENT = TestClient(app)


def headers(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def isolated(monkeypatch):
    if os.environ.get("RUN_DB_TESTS") != "1":
        pytest.skip("Enable RUN_DB_TESTS for Neon integration tests.")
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


def test_evaluator_contract_and_ownership(isolated):
    owners = []
    for diet in ("veg", "jain", "eggetarian", "nonveg"):
        issued = CLIENT.post("/api/eval/token", json={**BASE, "diet": diet})
        assert issued.status_code == 200 and set(issued.json()) == {"token"}
        assert issued.headers["cache-control"] == "no-store"
        token = issued.json()["token"]
        profile = CLIENT.get("/api/profile", headers=headers(token)).json()
        assert profile["diet"] == diet and profile["allergens"] == ["peanut"]
        owners.append((auth_api.resolve_token(token), token))
    assert len({owner for owner, _ in owners}) == 4
    carts = [isolated.scalar(text("SELECT id FROM carts WHERE user_id=:id"), {"id": owner})
             for owner, _ in owners]
    assert None not in carts and len(set(carts)) == 4
    first, second = [headers(token) for _, token in owners[:2]]
    assert CLIENT.patch("/api/profile", headers=first, json={"budget": 250.50}).status_code == 200
    assert float(CLIENT.get("/api/profile", headers=second).json()["budget"]) == 500
    assert CLIENT.patch("/api/profile", headers=first, json={"user_id": str(owners[1][0])}).status_code == 422
    assert CLIENT.post("/api/eval/token", json={**BASE, "diet": "other"}).status_code == 422


def test_signup_login(isolated):
    email = f"{uuid4()}@example.org"
    account = {**BASE, "email": email, "password": "Correct horse! long pass",
               "address": "Test address", "lat": 18.5, "lng": 73.8}
    assert CLIENT.post("/api/auth/signup", json=account).status_code == 201
    assert CLIENT.post("/api/auth/signup", json=account).status_code == 409
    stored = isolated.scalar(text("SELECT password_hash FROM users WHERE email=:email"), {"email": email})
    assert stored.startswith("$argon2id$") and passwords.verify(stored, account["password"])
    login = {"email": email.upper(), "password": account["password"]}
    response = CLIENT.post("/api/auth/login", json=login)
    assert response.status_code == 200
    profile = CLIENT.get("/api/profile", headers=headers(response.json()["token"])).json()
    assert profile["address"] == "Test address"
    unknown = CLIENT.post("/api/auth/login", json={**login, "email": "absent@example.org"})
    wrong = CLIENT.post("/api/auth/login", json={**login, "password": "incorrect"})
    assert wrong.status_code == unknown.status_code == 401 and wrong.json() == unknown.json()
    invalid = CLIENT.post("/api/auth/signup", json={**account, "password": "short"})
    assert invalid.status_code == 422 and "short" not in invalid.text


def test_token_rejections(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-only-material" * 3)
    signing_key.cache_clear()
    try:
        claims = jwt.decode(create_token(uuid4()), signing_key(), algorithms=["HS256"], audience="twiggy-commerce")
        tokens = ["invalid"] + [
            jwt.encode({**claims, **change}, key, algorithm="HS256")
            for change, key in [({"exp": 1}, signing_key()), ({"aud": "other"}, signing_key()),
                                ({"iss": "other"}, signing_key()), ({}, "other-test-material" * 3)]
        ]
        for auth in [{}, *(headers(token) for token in tokens)]:
            assert CLIENT.get("/api/profile", headers=auth).status_code == 401
    finally:
        signing_key.cache_clear()


def test_database_rate_limit(isolated):
    from fastapi import HTTPException
    auth_api.rate_limit("test", "example", 1)
    with pytest.raises(HTTPException) as exc:
        auth_api.rate_limit("test", "example", 1)
    assert exc.value.status_code == 429
