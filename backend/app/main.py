from typing import Literal
import hashlib
import hmac
import secrets
from starlette.middleware.sessions import SessionMiddleware

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .google_auth import router as google_router
from .chat import router as chat_router
from .auth_api import router
from .commerce_api import router as commerce_router
from .images_api import router as images_router
from .mcp_server import authenticated_transport, transport
from .groups.api import router as groups_router
from .suggestions.api import router as suggestions_router
from .config import Settings


class ImageBodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"].rstrip("/") != "/api/images/dishes":
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > 32768:
                error = JSONResponse({"detail": "Image request too large."}, status_code=413)
                return await error(scope, receive, send)
            if not message.get("more_body"):
                break

        async def replay():
            nonlocal body
            if body is None:
                return await receive()
            data, body = bytes(body), None
            return {"type": "http.request", "body": data}

        await self.app(scope, replay, send)


settings = Settings()
app = FastAPI(title="Twiggy Genie", version="0.1.0", lifespan=transport.router.lifespan_context)
# OAuth state and the short-lived onboarding identity use a separate signed cookie.
oauth_secret = (hmac.new(settings.jwt_secret.get_secret_value().encode(), b"twiggy-google-oauth", hashlib.sha256).hexdigest()
                if settings.jwt_secret and len(settings.jwt_secret.get_secret_value().encode()) >= 32
                else secrets.token_hex(32))
app.add_middleware(SessionMiddleware, secret_key=oauth_secret, session_cookie="twiggy_oauth",
                   path="/api/auth/google", max_age=600, same_site="lax",
                   https_only=settings.frontend_origin.startswith("https://"))
app.add_middleware(ImageBodyLimit)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Twiggy-Client"],
)


@app.get("/health")
def health() -> dict[str, Literal["ok"]]:
    """Check that this API process can handle a request."""
    return {"status": "ok"}


app.include_router(router)
app.include_router(google_router)
app.include_router(commerce_router)
app.include_router(images_router)
app.include_router(chat_router)
app.include_router(groups_router)
app.include_router(suggestions_router)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Validation details can otherwise echo submitted passwords.
    return JSONResponse(status_code=422, content={"detail": "Invalid request fields."})


@app.middleware("http")
async def private_responses(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if settings.frontend_origin.startswith("https://"):
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response

app.mount('', authenticated_transport)
