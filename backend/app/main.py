from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings

settings = Settings()
app = FastAPI(title="Twiggy Genie", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_methods=["GET"],
)


@app.get("/health")
def health() -> dict[str, Literal["ok"]]:
    """Check that this API process can handle a request."""
    return {"status": "ok"}
