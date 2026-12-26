import hashlib
import hmac
import json
import secrets
from functools import lru_cache
from uuid import UUID, uuid4

from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text

from app.config import Settings
from app.coverage import validate_location
from app.db import get_engine
from app.profile_types import CENTERS, EvalProfile, Login, Profile, ProfilePatch, Signup, Token
from app.security import create_token, passwords, resolve_token, signing_key, unauthorized

router = APIRouter(prefix="/api")
engine = lru_cache(maxsize=1)(get_engine)
bearer = HTTPBearer(auto_error=False)
PROFILE_COLUMNS = "city, address, lat, lng, diet, allergens, default_budget AS budget"


@lru_cache
def dummy_hash():
    return passwords.hash(secrets.token_urlsafe(32))


def rate_limit(route, client, limit, seconds=60):
    check_limits((route, client, limit, seconds))


def check_limits(*windows):
    # Reserve all budgets together. A failed reservation rolls back the others.
    with engine().begin() as conn:
        conn.execute(text("DELETE FROM auth_rate_limits WHERE resets_at <= now()"))
        for window in windows:
            reserve(conn, *window)


def reserve(conn, route, client, limit, seconds):
    bucket = hmac.new(signing_key().encode(), f"{route}:{client}".encode(), hashlib.sha256).hexdigest()
    allowed = conn.scalar(text("""
        INSERT INTO auth_rate_limits VALUES (:bucket, 1, now() + :seconds * interval '1 second')
        ON CONFLICT (bucket) DO UPDATE SET attempts = auth_rate_limits.attempts + 1
        WHERE auth_rate_limits.attempts < :limit RETURNING attempts
    """), {"bucket": bucket, "limit": limit, "seconds": seconds})
    if allowed is None or limit < 1:
        raise HTTPException(429, "Request limit reached. Try again later.",
                            headers={"Retry-After": str(seconds)})


def limit_request(request, limit):
    rate_limit(request.url.path, request.client.host if request.client else "unknown", limit)


COOKIE = "twiggy_session"


def session_digest(token):
    # Bind revocation to the signed header and payload, including the random jti.
    return hashlib.sha256(token.rsplit(".", 1)[0].encode()).hexdigest()


def active_user(token: str) -> UUID:
    owner = resolve_token(token)
    with engine().connect() as conn:
        if conn.scalar(text("SELECT 1 FROM revoked_sessions WHERE digest=:digest"),
                       {"digest": session_digest(token)}):
            raise unauthorized()
    return owner


def check_browser(request):
    # A same-origin fetch must supply a non-simple header. Reject other origins
    # even when a caller can cause a browser to send ambient credentials.
    origin = request.headers.get("origin")
    if request.headers.get("x-twiggy-client") != "web" or (
        origin and origin != Settings().frontend_origin.rstrip("/")
    ):
        raise HTTPException(403, "Untrusted browser request.")


def access_token(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if credentials:
        return credentials.credentials
    token = request.cookies.get(COOKIE)
    if not token or "authorization" in request.headers:
        raise unauthorized()
    check_browser(request)
    return token


def current_user(token: str = Depends(access_token)) -> UUID:
    return active_user(token)


@router.post("/auth/logout")
def logout(response: Response, token: str = Depends(access_token), owner=Depends(current_user)):
    with engine().begin() as conn:
        conn.execute(text("DELETE FROM revoked_sessions WHERE expires_at <= now()"))
        conn.execute(text("""
            INSERT INTO revoked_sessions VALUES (:digest, now() + interval '1 hour')
            ON CONFLICT DO NOTHING
        """), {"digest": session_digest(token)})
    response.delete_cookie(COOKIE, path="/api", httponly=True, samesite="strict",
                           secure=Settings().frontend_origin.startswith("https://"))
    return {"signed_out": True}


def public_evaluator(owner):
    with engine().connect() as conn:
        return conn.scalar(text("SELECT public_eval FROM users WHERE id=:u"), {"u": owner})


def register(profile, email=None, password_hash=None, public_eval=False):
    user_id = uuid4()
    lat, lng = CENTERS[profile.city]
    with engine().begin() as conn:
        inserted = conn.scalar(text("""
            INSERT INTO users (id, email, password_hash, is_eval_user, public_eval)
            VALUES (:id, :email, :hash, :eval, :public)
            ON CONFLICT (email) DO NOTHING RETURNING id
        """), {"id": user_id, "email": email, "hash": password_hash, "eval": email is None, "public": public_eval})
        if inserted is None:
            return None
        conn.execute(text("""
            INSERT INTO profiles (user_id, city, diet, allergens, default_budget, address, lat, lng, order_preferences_required)
            VALUES (:id, :city, :diet, CAST(:allergens AS jsonb), :budget, :address, :lat, :lng, :require_preferences)
        """), {"id": user_id, "city": profile.city, "diet": profile.diet,
               "allergens": json.dumps(profile.allergens), "budget": profile.budget,
               "address": getattr(profile, "address", None), "lat": getattr(profile, "lat", lat),
               "lng": getattr(profile, "lng", lng), "require_preferences": email is not None})
        conn.execute(text("INSERT INTO carts (id, user_id) VALUES (:id, :owner)"),
                     {"id": uuid4(), "owner": user_id})
    return user_id


@router.post("/eval/token", response_model=Token)
def eval_token(profile: EvalProfile, request: Request):
    key = Settings().eval_api_key
    expected = key.get_secret_value().encode() if key else b""
    supplied = request.headers.get("x-eval-key")
    if supplied is not None:
        if len(expected) < 32:
            raise HTTPException(403, "Trusted evaluator access is disabled.")
        if not hmac.compare_digest(supplied.encode(), expected):
            raise unauthorized()
    limit_request(request, 60)
    return Token(token=create_token(register(profile, public_eval=supplied is None)))


@router.post("/auth/signup", status_code=202)
def signup(data: Signup, request: Request):
    validate_location(data.city, data.lat, data.lng)
    limit_request(request, 10)
    register(data, data.email.casefold(), passwords.hash(data.password.get_secret_value()))
    return {"message": "If the address was available, your account is ready. Please sign in."}


@router.post("/auth/login")
def login(data: Login, request: Request, response: Response):
    browser = "x-twiggy-client" in request.headers
    if browser:
        check_browser(request)
    email = data.email.casefold()
    # The deployment proxy must supply a trusted peer address.
    peer = request.client.host if request.client else "unknown"
    check_limits(("login", peer, 15, 60), ("login-pair", f"{peer}:{email}", 6, 60))
    with engine().connect() as conn:
        row = conn.execute(text("""
            SELECT id, password_hash FROM users WHERE email=:email AND NOT is_eval_user
        """), {"email": email}).one_or_none()
    try:
        passwords.verify(row.password_hash if row else dummy_hash(), data.password.get_secret_value())
    except VerifyMismatchError:
        raise unauthorized() from None
    if not row:
        raise unauthorized()
    token = create_token(row.id)
    if browser:
        response.set_cookie(COOKIE, token, path="/api", max_age=3600, httponly=True,
                            secure=Settings().frontend_origin.startswith("https://"), samesite="strict")
        return {"signed_in": True}
    return Token(token=token)


@router.get("/profile", response_model=Profile)
def read_profile(user_id: UUID = Depends(current_user)):
    with engine().connect() as conn:
        row = conn.execute(text(f"SELECT {PROFILE_COLUMNS} FROM profiles WHERE user_id=:id"),
                           {"id": user_id}).mappings().one_or_none()
    if row is None:
        raise unauthorized()
    return row


@router.patch("/profile", response_model=Profile)
def edit_profile(data: ProfilePatch, user_id: UUID = Depends(current_user)):
    values = data.model_dump(exclude_unset=True)
    assignments = []
    for field in values:
        column = "default_budget" if field == "budget" else field
        expr = f":{field}"
        if field == "allergens":
            values[field] = json.dumps(values[field])
            expr = "CAST(:allergens AS jsonb)"
        assignments.append(f"{column}={expr}")
    with engine().begin() as conn:
        if {"city", "lat", "lng"} & data.model_fields_set:
            current = conn.execute(text("SELECT city,lat,lng FROM profiles WHERE user_id=:id FOR UPDATE"),
                                   {"id": user_id}).mappings().one_or_none()
            if current is None:
                raise unauthorized()
            validate_location(values.get("city", current["city"]), values.get("lat", current["lat"]),
                              values.get("lng", current["lng"]))
        row = conn.execute(text(
            f"UPDATE profiles SET {', '.join(assignments)}, version=version+1 "
            f"WHERE user_id=:id RETURNING {PROFILE_COLUMNS}"
        ), {**values, "id": user_id}).mappings().one_or_none()
        if row is None:
            raise unauthorized()
        conn.execute(text("UPDATE order_previews SET expires_at=now() WHERE user_id=:id AND expires_at>now()"),
                     {"id": user_id})
    return row
