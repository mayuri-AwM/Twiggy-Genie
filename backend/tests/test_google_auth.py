import time
from contextlib import contextmanager
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import auth_api, google_auth
from app.main import app
from app.security import signing_key


def configure(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-secret")
    monkeypatch.setenv("JWT_SECRET", "test-only-secret-" * 4)
    monkeypatch.setenv("FRONTEND_ORIGIN", "http://localhost:5173")
    monkeypatch.setattr(auth_api, "limit_request", lambda *args: None)
    signing_key.cache_clear()


def test_authorization_uses_state_nonce_and_pkce(monkeypatch):
    configure(monkeypatch)
    from authlib.integrations.starlette_client import StarletteOAuth2App

    async def metadata(self):
        return {"authorization_endpoint": "https://accounts.google.com/o/oauth2/v2/auth",
                "token_endpoint": "https://oauth2.googleapis.com/token",
                "issuer": "https://accounts.google.com",
                "jwks_uri": "https://www.googleapis.com/oauth2/v3/certs"}

    monkeypatch.setattr(StarletteOAuth2App, "load_server_metadata", metadata)
    client = TestClient(app)
    response = client.get("/api/auth/google/start", follow_redirects=False)
    assert response.status_code == 302
    params = parse_qs(urlparse(response.headers["location"]).query)
    assert params["state"] and params["nonce"] and params["code_challenge"]
    assert params["code_challenge_method"] == ["S256"]
    assert params["redirect_uri"] == ["http://localhost:5173/api/auth/google/callback"]
    bad = client.get("/api/auth/google/callback?code=invalid&state=wrong", follow_redirects=False)
    assert bad.status_code == 303 and "google=failed" in bad.headers["location"]
    signing_key.cache_clear()


def test_verified_subject_requires_google_and_verified_email():
    valid = {"id_token": "verified-by-authlib", "userinfo": {
        "iss": "https://accounts.google.com", "sub": "123456", "email_verified": True}}
    assert google_auth.verified_subject(valid) == "123456"
    for change in ({"iss": "https://evil.example"}, {"email_verified": False}, {"sub": ""}):
        with pytest.raises(ValueError):
            google_auth.verified_subject({**valid, "userinfo": {**valid["userinfo"], **change}})
    with pytest.raises(ValueError):
        google_auth.verified_subject({"userinfo": valid["userinfo"]})


def test_callback_session_and_replay_protection(monkeypatch):
    configure(monkeypatch)
    owner = uuid4()

    class FakeGoogle:
        async def authorize_access_token(self, request):
            return {"id_token": "verified-by-authlib", "userinfo": {
                "iss": "https://accounts.google.com", "sub": "123456", "email_verified": True}}

    class FakeDb:
        @contextmanager
        def begin(self):
            yield SimpleNamespace(scalar=lambda *args, **kwargs: owner)

    monkeypatch.setattr(google_auth, "google_client", lambda: FakeGoogle())
    monkeypatch.setattr(auth_api, "engine", lambda: FakeDb())
    client = TestClient(app)
    callback = client.get("/api/auth/google/callback", follow_redirects=False)
    assert callback.status_code == 303 and "google=complete" in callback.headers["location"]
    headers = {"X-Twiggy-Client": "web"}
    assert client.post("/api/auth/google/session", json=None).status_code == 403
    response = client.post("/api/auth/google/session", headers=headers, json=None)
    assert response.status_code == 200 and response.json()["signed_in"]
    assert auth_api.COOKIE in response.cookies
    assert client.post("/api/auth/google/session", headers=headers, json=None).status_code == 401
    signing_key.cache_clear()


def test_new_google_user_completes_profile(monkeypatch):
    configure(monkeypatch)
    owner = uuid4()
    statements = []

    class FakeGoogle:
        async def authorize_access_token(self, request):
            return {"id_token": "verified-by-authlib", "userinfo": {
                "iss": "https://accounts.google.com", "sub": "new-subject", "email_verified": True}}

    class FakeConnection:
        def scalar(self, statement, params):
            if "INSERT INTO users" in str(statement):
                return owner
            return None

        def execute(self, statement, params):
            statements.append((str(statement), params))

    class FakeDb:
        @contextmanager
        def begin(self):
            yield FakeConnection()

    monkeypatch.setattr(google_auth, "google_client", lambda: FakeGoogle())
    monkeypatch.setattr(auth_api, "engine", lambda: FakeDb())
    client = TestClient(app)
    client.get("/api/auth/google/callback", follow_redirects=False)
    headers = {"X-Twiggy-Client": "web"}
    assert client.post("/api/auth/google/session", headers=headers, json=None).status_code == 409
    profile = {"city": "Pune", "address": "12 Main Road", "lat": 18.52, "lng": 73.85, "allergens": ["dairy"]}
    response = client.post("/api/auth/google/session", headers=headers, json=profile)
    assert response.status_code == 200
    assert any("INSERT INTO profiles" in sql for sql, _ in statements)
    assert any("INSERT INTO carts" in sql for sql, _ in statements)
    signing_key.cache_clear()
