from datetime import datetime, timedelta, timezone
from functools import lru_cache
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from fastapi import HTTPException

from app.config import Settings

passwords = PasswordHasher()
ISSUER = "twiggy-genie"
AUDIENCE = "twiggy-commerce"


@lru_cache
def signing_key() -> str:
    secret = Settings().jwt_secret
    if not secret or len(secret.get_secret_value().encode()) < 32:
        raise HTTPException(503, "Authentication is not configured.")
    return secret.get_secret_value()


def create_token(user_id: UUID) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "jti": str(uuid4()), "iat": now, "exp": now + timedelta(hours=1),
         "iss": ISSUER, "aud": AUDIENCE},
        signing_key(), algorithm="HS256",
    )


def unauthorized():
    return HTTPException(401, "Invalid credentials.", headers={"WWW-Authenticate": "Bearer"})


def resolve_token(token: str) -> UUID:
    try:
        claims = jwt.decode(
            token, signing_key(), algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE,
            options={"require": ["sub", "iat", "exp", "iss", "aud"]},
        )
        return UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        raise unauthorized() from None
