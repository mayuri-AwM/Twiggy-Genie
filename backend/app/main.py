from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .auth_api import router
from .commerce_api import router as commerce_router
from .config import Settings

settings = Settings()
app = FastAPI(title="Twiggy Genie", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
def health() -> dict[str, Literal["ok"]]:
    """Check that this API process can handle a request."""
    return {"status": "ok"}


app.include_router(router)
app.include_router(commerce_router)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Validation details can otherwise echo submitted passwords.
    return JSONResponse(status_code=422, content={"detail": "Invalid request fields."})


@app.middleware("http")
async def private_responses(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response
