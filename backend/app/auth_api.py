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


def rate_limit(route, client, limit):
    # Only trust the immediate peer. Deploy behind a correctly configured proxy.
    bucket = hmac.new(signing_key().encode(), f"{route}:{client}".encode(), hashlib.sha256).hexdigest()
    with engine().begin() as conn:
        conn.execute(text("DELETE FROM auth_rate_limits WHERE resets_at <= now()"))
        allowed = conn.scalar(text("""
            INSERT INTO auth_rate_limits VALUES (:bucket, 1, now() + interval '1 minute')
            ON CONFLICT (bucket) DO UPDATE SET attempts = auth_rate_limits.attempts + 1
            WHERE auth_rate_limits.attempts < :limit RETURNING attempts
        """), {"bucket": bucket, "limit": limit})
    if allowed is None:
        raise HTTPException(429, "Try again shortly.", headers={"Retry-After": "60"})


def limit_request(request, limit):
    rate_limit(request.url.path, request.client.host if request.client else "unknown", limit)


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> UUID:
    if not credentials:
        raise unauthorized()
    return resolve_token(credentials.credentials)


def register(profile, email=None, password_hash=None):
    user_id = uuid4()
    token = create_token(user_id)
    lat, lng = CENTERS[profile.city]
    with engine().begin() as conn:
        inserted = conn.scalar(text("""
            INSERT INTO users (id, email, password_hash, is_eval_user)
            VALUES (:id, :email, :hash, :eval)
            ON CONFLICT (email) DO NOTHING RETURNING id
        """), {"id": user_id, "email": email, "hash": password_hash, "eval": email is None})
        if inserted is None:
            raise HTTPException(409, "Unable to register with these details.")
        conn.execute(text("""
            INSERT INTO profiles (user_id, city, diet, allergens, default_budget, address, lat, lng, order_preferences_required)
            VALUES (:id, :city, :diet, CAST(:allergens AS jsonb), :budget, :address, :lat, :lng, :require_preferences)
        """), {"id": user_id, "city": profile.city, "diet": profile.diet,
               "allergens": json.dumps(profile.allergens), "budget": profile.budget,
               "address": getattr(profile, "address", None), "lat": getattr(profile, "lat", lat),
               "lng": getattr(profile, "lng", lng), "require_preferences": email is not None})
        conn.execute(text("INSERT INTO carts (id, user_id) VALUES (:id, :owner)"),
                     {"id": uuid4(), "owner": user_id})
    return Token(token=token)


@router.post("/eval/token", response_model=Token)
def eval_token(profile: EvalProfile, request: Request):
    limit_request(request, 60)
    return register(profile)


@router.post("/auth/signup", response_model=Token, status_code=201)
def signup(data: Signup, request: Request):
    limit_request(request, 10)
    return register(data, data.email.casefold(), passwords.hash(data.password.get_secret_value()))


@router.post("/auth/login", response_model=Token)
def login(data: Login, request: Request):
    limit_request(request, 15)
    email = data.email.casefold()
    rate_limit("login-account", email, 15)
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
    return Token(token=create_token(row.id))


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
        row = conn.execute(text(
            f"UPDATE profiles SET {', '.join(assignments)}, version=version+1 "
            f"WHERE user_id=:id RETURNING {PROFILE_COLUMNS}"
        ), {**values, "id": user_id}).mappings().one_or_none()
        if row is None:
            raise unauthorized()
        conn.execute(text("UPDATE order_previews SET expires_at=now() WHERE user_id=:id AND expires_at>now()"),
                     {"id": user_id})
    return row
