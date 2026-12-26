"""Google OIDC login using Authlib and Twiggy's existing browser sessions."""
import logging
import time
from uuid import uuid4
import json

from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from app import auth_api
from app.config import Settings
from app.coverage import validate_location
from app.profile_types import SocialProfile
from app.security import create_token, signing_key

router = APIRouter(prefix="/api/auth/google")
log = logging.getLogger(__name__)


def google_client():
    settings = Settings()
    secret = settings.google_client_secret
    if not settings.google_client_id or not secret or not secret.get_secret_value():
        raise HTTPException(503, "Google sign-in is not configured.")
    signing_key()
    oauth = OAuth()
    return oauth.register(
        name="google", client_id=settings.google_client_id, client_secret=secret.get_secret_value(),
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile", "code_challenge_method": "S256"},
    )


def verified_subject(token):
    # Authlib validates the ID token signature, audience, expiry and saved nonce.
    info = token.get("userinfo") if token.get("id_token") else None
    if not info or info.get("iss") not in ("https://accounts.google.com", "accounts.google.com"):
        raise ValueError("Invalid Google issuer")
    subject = info.get("sub")
    if not isinstance(subject, str) or not 1 <= len(subject) <= 255 or info.get("email_verified") is not True:
        raise ValueError("Unverified Google identity")
    return subject


@router.get("/start")
async def start(request: Request):
    try:
        client = google_client()
    except HTTPException:
        return RedirectResponse("/login?google=unavailable", status_code=303)
    await run_in_threadpool(auth_api.limit_request, request, 30)
    request.session.clear()
    callback = Settings().frontend_origin.rstrip("/") + "/api/auth/google/callback"
    try:
        return await client.authorize_redirect(request, callback)
    except Exception as exc:
        log.warning("Google authorization could not start: %s", type(exc).__name__)
        request.session.clear()
        return RedirectResponse("/login?google=failed", status_code=303)


@router.get("/callback")
async def callback(request: Request):
    try:
        token = await google_client().authorize_access_token(request)
        subject = verified_subject(token)
        request.session.clear()
        request.session["google_identity"] = {"sub": subject, "expires": int(time.time()) + 300}
        return RedirectResponse("/login?google=complete", status_code=303)
    except Exception as exc:
        # OAuth errors may contain codes or tokens. Never log their contents.
        log.warning("Google callback failed: %s", type(exc).__name__)
        request.session.clear()
        return RedirectResponse("/login?google=failed", status_code=303)


@router.post("/session")
def session(request: Request, response: Response, profile: SocialProfile | None = None):
    auth_api.check_browser(request)
    auth_api.limit_request(request, 30)
    identity = request.session.get("google_identity", {})
    subject = identity.get("sub")
    if not isinstance(subject, str) or identity.get("expires", 0) <= time.time():
        raise HTTPException(401, "Google sign-in expired. Please start again.")
    with auth_api.engine().begin() as conn:
        owner = conn.scalar(text("SELECT id FROM users WHERE google_sub=:sub"), {"sub": subject})
        if owner is None:
            if profile is None:
                raise HTTPException(409, {"code": "ONBOARDING_REQUIRED"})
            validate_location(profile.city, profile.lat, profile.lng)
            owner = conn.scalar(text("""
                INSERT INTO users(id,google_sub) VALUES (:id,:sub)
                ON CONFLICT (google_sub) DO NOTHING RETURNING id
            """), {"id": uuid4(), "sub": subject})
            if owner is None:
                owner = conn.scalar(text("SELECT id FROM users WHERE google_sub=:sub"), {"sub": subject})
            else:
                conn.execute(text("""
                    INSERT INTO profiles(user_id,city,address,lat,lng,diet,allergens,order_preferences_required)
                    VALUES (:id,:city,:address,:lat,:lng,'nonveg',CAST(:allergens AS jsonb),true)
                """), {"id": owner, **profile.model_dump(exclude={"allergens"}),
                        "allergens": json.dumps(profile.allergens)})
                conn.execute(text("INSERT INTO carts(id,user_id) VALUES (:id,:owner)"),
                             {"id": uuid4(), "owner": owner})
    request.session.clear()
    response.set_cookie(auth_api.COOKIE, create_token(owner), path="/api", max_age=3600,
                        httponly=True, secure=Settings().frontend_origin.startswith("https://"), samesite="strict")
    return {"signed_in": True}
