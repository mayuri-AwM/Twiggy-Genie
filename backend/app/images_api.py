"""Cached dish thumbnail lookup via Unsplash API.

Keeps UNSPLASH_ACCESS_KEY server-side and normalizes dish names to their base
dish (47 unique keys across all 3,000 catalogue dishes) to stay well within
Unsplash demo rate limits.
"""
import re
from threading import Lock

import httpx
from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import auth_api
from app.config import Settings
from app.profile_types import Input

router = APIRouter(prefix="/api")

_PAREN_RE = re.compile(r"\s*\([^)]*\)\s*")
_SPACE_RE = re.compile(r"\s+")
_mem_cache: dict[str, dict] = {}
_mem_lock = Lock()
UNSPLASH_SEARCH_URL = "https://api.unsplash.com/search/photos"


def normalize_dish_name(name: str) -> str:
    """Strip variant suffixes like (Regular), (Special), (Combo), (Large)."""
    cleaned = _PAREN_RE.sub(" ", name or "")
    return _SPACE_RE.sub(" ", cleaned).strip().casefold()


class ImageBatchRequest(Input):
    names: list[str] = Field(default_factory=list, max_length=60)


def _read_db_cache(keys: list[str]) -> dict[str, dict]:
    if not keys:
        return {}
    found: dict[str, dict] = {}
    try:
        with auth_api.engine().connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT query_key, image_url, thumb_url, attribution_name, attribution_url "
                    "FROM dish_images WHERE query_key = ANY(:keys)"
                ),
                {"keys": keys},
            ).mappings()
            for row in rows:
                if row["thumb_url"] or row["image_url"]:
                    found[row["query_key"]] = {
                        "url": row["thumb_url"] or row["image_url"],
                        "credit_name": row["attribution_name"] or "",
                        "credit_url": row["attribution_url"] or "",
                    }
    except SQLAlchemyError:
        return {}
    return found


def _write_db_cache(key: str, entry: dict) -> None:
    try:
        with auth_api.engine().begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO dish_images "
                    "(query_key, image_url, thumb_url, attribution_name, attribution_url, updated_at) "
                    "VALUES (:k, :img, :thumb, :aname, :aurl, now()) "
                    "ON CONFLICT (query_key) DO UPDATE SET "
                    "image_url = EXCLUDED.image_url, thumb_url = EXCLUDED.thumb_url, "
                    "attribution_name = EXCLUDED.attribution_name, "
                    "attribution_url = EXCLUDED.attribution_url, updated_at = now()"
                ),
                {
                    "k": key,
                    "img": entry.get("url", ""),
                    "thumb": entry.get("url", ""),
                    "aname": entry.get("credit_name", ""),
                    "aurl": entry.get("credit_url", ""),
                },
            )
    except SQLAlchemyError:
        pass


_FALLBACK_QUERIES = {
    "rasmalai": "indian sweet dessert",
    "peanut chikki": "peanut brittle candy",
    "dabeli": "indian street food",
    "millet khichdi": "indian rice bowl",
    "rava upma": "south indian breakfast",
    "sprouts chaat": "indian salad bowl",
    "medu vada": "south indian food",
    "veg thali": "indian thali",
    "schezwan fried rice": "fried rice",
    "veg hakka noodles": "hakka noodles",
    "veg manchurian": "manchurian food",
}


def _unsplash_search(query: str, access_key: str, client: httpx.Client) -> tuple[dict | None, bool]:
    try:
        response = client.get(
            UNSPLASH_SEARCH_URL,
            params={
                "query": query,
                "per_page": 1,
                "content_filter": "high",
            },
            headers={
                "Authorization": f"Client-ID {access_key}",
                "Accept-Version": "v1",
            },
        )
    except httpx.HTTPError:
        return None, False
    if response.status_code in (403, 429):
        return None, True
    if response.status_code != 200:
        return None, False
    results = response.json().get("results") or []
    if not results:
        return None, False
    photo = results[0]
    urls = photo.get("urls") or {}
    thumb = urls.get("regular") or urls.get("small") or urls.get("thumb")
    if not thumb:
        return None, False
    user = photo.get("user") or {}
    profile_link = ((user.get("links") or {}).get("html")) or ""
    if profile_link:
        profile_link += "?utm_source=twiggy_genie&utm_medium=referral"
    return (
        {
            "url": thumb,
            "credit_name": user.get("name") or "",
            "credit_url": profile_link,
        },
        False,
    )


def _fetch_unsplash(key: str, access_key: str, client: httpx.Client) -> tuple[dict | None, bool]:
    """Return (entry, rate_limited). Try exact dish name, then broader fallback."""
    entry, rate_limited = _unsplash_search(key, access_key, client)
    if entry or rate_limited:
        return entry, rate_limited
    fallback = _FALLBACK_QUERIES.get(key)
    if fallback:
        entry, rate_limited = _unsplash_search(fallback, access_key, client)
        if entry or rate_limited:
            return entry, rate_limited
    return _unsplash_search("indian food", access_key, client)


@router.post("/images/dishes")
def resolve_dish_images(
    data: ImageBatchRequest,
    owner=Depends(auth_api.current_user),
) -> dict[str, dict[str, dict]]:
    unique_keys = list(dict.fromkeys(k for n in data.names if (k := normalize_dish_name(n))))
    if not unique_keys:
        return {"images": {}}

    images: dict[str, dict] = {}
    missing: list[str] = []
    with _mem_lock:
        for key in unique_keys:
            if key in _mem_cache:
                images[key] = _mem_cache[key]
            else:
                missing.append(key)

    if missing:
        db_hits = _read_db_cache(missing)
        if db_hits:
            with _mem_lock:
                _mem_cache.update(db_hits)
            images.update(db_hits)
            missing = [k for k in missing if k not in db_hits]

    settings = Settings()
    access_key = settings.unsplash_access_key.get_secret_value().strip() if settings.unsplash_access_key else ""
    if missing and access_key:
        # Cap live Unsplash requests per batch to protect the demo rate limit.
        with httpx.Client(timeout=5.0) as client:
            for key in missing[:12]:
                entry, rate_limited = _fetch_unsplash(key, access_key, client)
                if rate_limited:
                    break
                if entry:
                    with _mem_lock:
                        _mem_cache[key] = entry
                    _write_db_cache(key, entry)
                    images[key] = entry

    return {"images": images}
