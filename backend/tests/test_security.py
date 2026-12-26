from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from google.genai import types
from sqlalchemy import text

from app import auth_api, chat, images_api
from app.main import app

PROFILE = {"diet": "veg", "city": "Pune", "budget": 500, "allergens": []}
EVAL = {"X-Eval-Key": "test-evaluator-key-only-" * 2}
web = {"X-Twiggy-Client": "web", "Origin": "https://example.org"}


def issue(client):
    issued = client.post("/api/eval/token", json=PROFILE, headers=EVAL)
    assert issued.status_code == 200
    return {"Authorization": "Bearer " + issued.json()["token"]}


def test_public_evaluator_contract_and_trusted_key(isolated, monkeypatch):
    client = TestClient(app)
    for _ in range(2):
        r = client.post("/api/eval/token", json=PROFILE)
        assert r.status_code == 200 and set(r.json()) == {"token"}
        bearer = {"Authorization": "Bearer " + r.json()["token"]}
        assert client.get("/api/profile", headers=bearer).json()["city"] == "Pune"
        assert client.post("/api/chat/stream", headers=bearer, json={"message": "hello"}).status_code == 403
    assert client.post("/api/eval/token", json=PROFILE, headers={"X-Eval-Key":"incorrect"}).status_code == 401
    monkeypatch.setenv("EVAL_API_KEY", "")
    assert client.post("/api/eval/token", json=PROFILE, headers=EVAL).status_code == 403
    for diet in ("veg", "jain", "eggetarian", "nonveg"):
        profile = {**PROFILE, "diet":diet, "allergens":["peanut"]}
        result = client.post("/api/eval/token", json=profile)
        assert result.status_code == 200 and set(result.json()) == {"token"}
        headers = {"Authorization": "Bearer " + result.json()["token"]}
        saved = client.get("/api/profile", headers=headers).json()
        assert saved["diet"] == diet and saved["allergens"] == ["peanut"] and float(saved["budget"]) == 500


def test_cookie_csrf_logout_and_session_isolation(isolated, monkeypatch):
    monkeypatch.setenv("FRONTEND_ORIGIN", web["Origin"])
    client = TestClient(app, base_url=web["Origin"])
    login = {"email": f"{uuid4()}@example.org", "password": "Test-only password!"}
    account = {**PROFILE, **login, "address": "Test address", "lat": 18.5, "lng": 73.8}
    assert client.post("/api/auth/signup", json=account).status_code == 202
    other = client.post("/api/auth/login", json=login).json()["token"]
    result = client.post("/api/auth/login", headers=web, json=login)
    assert result.json() == {"signed_in": True}
    assert all(s in result.headers["set-cookie"] for s in ("Secure", "HttpOnly", "SameSite=strict"))
    token = client.cookies.get(auth_api.COOKIE)
    assert token and token != other
    assert client.get("/api/profile", headers=web).status_code == 200
    for headers in ({}, {**web, "Origin": "https://other.example.org"}):
        assert client.post("/api/auth/logout", headers=headers).status_code == 403
    assert client.post("/api/auth/logout", headers=web).status_code == 200
    assert auth_api.COOKIE not in client.cookies
    replay = {"Authorization": "Bearer " + token}
    assert client.get("/api/profile", headers=replay).status_code == 401
    assert client.post("/mcp", headers=replay).status_code == 401
    assert client.get("/api/profile", headers={"Authorization": "Bearer " + other}).status_code == 200


def test_login_limit_does_not_lock_other_peers(isolated):
    client = TestClient(app, client=("127.0.0.1", 1))
    login = {"email": f"{uuid4()}@example.org", "password": "not correct"}
    auth_api.rate_limit("login-pair", "127.0.0.1:" + login["email"], 1)
    for _ in range(5):
        auth_api.rate_limit("login-pair", "127.0.0.1:" + login["email"], 6)
    assert client.post("/api/auth/login", json=login).status_code == 429
    other = TestClient(app, client=("127.0.0.2", 1))
    assert other.post("/api/auth/login", json=login).status_code == 401


def test_gemini_budget_is_shared_and_per_user(isolated):
    settings = SimpleNamespace(gemini_user_rpm=1, gemini_global_rpm=2, gemini_global_daily=10)
    owner = uuid4()
    chat.reserve_generation(owner, settings)
    with pytest.raises(HTTPException) as user:
        chat.reserve_generation(owner, settings)
    assert user.value.status_code == 429
    chat.reserve_generation(uuid4(), settings)
    with pytest.raises(HTTPException) as shared:
        chat.reserve_generation(uuid4(), settings)
    assert shared.value.status_code == 429


def test_image_limits_cache_and_expiry(isolated, monkeypatch):
    client = TestClient(app)
    headers = issue(client)
    monkeypatch.setenv("UNSPLASH_ACCESS_KEY", "")
    monkeypatch.setattr(images_api, "_mem_cache", {})
    def images(name):
        return client.post("/api/images/dishes", headers=headers, json={"names": [name]})
    assert images("a" * 33000).status_code == 413
    assert images("a" * 121).status_code == 422
    assert images("Unknown dish").status_code == 422
    images_api._write_db_cache("masala dosa", {"url": "https://images.unsplash.com/example"})
    assert "masala dosa" in images("Masala Dosa").json()["images"]
    isolated.execute(text("UPDATE dish_images SET updated_at=now()-interval '8 days' WHERE query_key='masala dosa'"))
    monkeypatch.setattr(images_api, "monotonic", lambda: float("inf"))
    assert images("Masala Dosa").json() == {"images": {}}
    owner = auth_api.resolve_token(headers["Authorization"].split()[1])
    for _ in range(27):
        auth_api.rate_limit("dish-images", owner, 30)
    assert images("Masala Dosa").status_code == 429


def test_only_explicit_followup_can_cancel(isolated, monkeypatch):
    client = TestClient(app)
    headers = issue(client)
    order_id = str(uuid4())
    calls = []
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    monkeypatch.setenv("LLM_MODEL", "fake")
    proposed = "request_cancellation"

    class FakeMCP:
        async def list_tools(self):
            return SimpleNamespace(tools=[])

        async def call_tool(self, name, arguments):
            calls.append((name, arguments))
            status = "CANCELLED" if name == "cancel_order" else "PLACED"
            return SimpleNamespace(is_error=False, structured_content={"status": status, "total": 120})

    @asynccontextmanager
    async def connect(token):
        yield FakeMCP()

    class Model:
        async def generate_content_stream(self, **kwargs):
            part = types.Part(function_call=types.FunctionCall(name=proposed, args={"order_id": order_id}))
            async def stream():
                yield SimpleNamespace(usage_metadata=None, candidates=[
                    SimpleNamespace(content=SimpleNamespace(parts=[part]))])
            return stream()

    @asynccontextmanager
    async def fake_ai():
        yield SimpleNamespace(models=Model())

    monkeypatch.setattr(chat, "connect", connect)
    monkeypatch.setattr(chat.genai, "Client", lambda **kwargs: SimpleNamespace(aio=fake_ai()))
    cid = None

    def turn(message):
        response = client.post("/api/chat/stream", headers=headers,
                               json={"message": message, "conversation_id": cid})
        assert response.status_code == 200
        return response.text

    assert "confirm cancellation" in turn("Cancel it")
    cid = str(isolated.scalar(text("SELECT id FROM conversations WHERE pending_cancel_id=:id"), {"id": order_id}))
    assert calls == [("track_order", {"order_id": order_id})]
    turn("yes")
    turn("confirm cancellation")
    assert len(calls) == 1
    turn("Cancel it")
    isolated.execute(text("UPDATE conversations SET cancel_until=now()-interval '1 second' WHERE id=:id"), {"id": cid})
    turn("confirm cancellation")
    assert len(calls) == 2
    turn("Cancel it")
    assert "is cancelled" in turn("confirm cancellation")
    turn("confirm cancellation")
    assert calls[3:] == [("cancel_order", {"order_id": order_id})]
    proposed = "cancel_order"
    turn("Find dinner")
    assert len(calls) == 4
