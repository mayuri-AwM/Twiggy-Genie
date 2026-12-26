from math import asin, ceil, cos, radians, sin, sqrt
import re

from fastapi import HTTPException
from sqlalchemy import text

from app.profile_types import Diet, Input
from pydantic import Field

DISH_ROWS = """
    SELECT d.*, r.name AS restaurant_name, r.city, r.cuisine, r.rating AS restaurant_rating,
           r.is_open, r.lat, r.lng
    FROM dishes d JOIN restaurants r ON r.id=d.restaurant_id
"""
KNOWN_ALLERGENS = {"dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"}


class Filters(Input):
    query: str = Field(default="", max_length=120)
    cuisine: str = Field(default="", max_length=80)
    diet: Diet | None = None
    max_price: int | None = Field(None, ge=0)
    min_rating: float = Field(0, ge=0, le=5)
    min_spice: int = Field(0, ge=0, le=5)
    max_eta_minutes: int | None = Field(None, ge=0)
    limit: int = Field(25, ge=1, le=100)


def reject(code, status=409):
    raise HTTPException(status, detail={"code": code})


def travel_minutes(profile, row):
    lat, lng, dest_lat, dest_lng = map(radians, (row["lat"], row["lng"], profile["lat"], profile["lng"]))
    a = sin((dest_lat-lat)/2)**2 + cos(lat)*cos(dest_lat)*sin((dest_lng-lng)/2)**2
    return ceil(2 * 6371 * asin(sqrt(min(1, a))) * 60 / 20)


def compatible(diet, dish):
    kind = dish["veg_type"]
    return (diet == "nonveg" or (diet == "eggetarian" and kind in {"veg", "egg"})
            or (kind == "veg" and (diet != "jain" or dish["jain_friendly"])))


def dietary_error(profile, dish):
    if not compatible(profile["diet"], dish):
        return "DIET_VIOLATION"
    allergens = set(profile["allergens"])
    if allergens - KNOWN_ALLERGENS:
        return "ALLERGEN_DATA_UNAVAILABLE"
    if any(allergen_evidence(allergens, dish).values()):
        return "ALLERGEN_BLOCKED"
    return None


ALLERGEN_NAMES = {
    "peanut": r"\b(peanuts?|groundnuts?)\b",
    "tree_nut": r"\b(cashews?|almonds?|walnuts?|pistachios?|tree nuts?)\b",
    "egg": r"\beggs?\b",
    "dairy": r"\b(paneer|milk|cheese|butter|cream|yogurt|curd|ghee|dairy)\b",
    "gluten": r"\b(wheat|gluten|maida|naan|roti)\b",
    "soy": r"\b(soy|soya|soybean|tofu)\b",
    "shellfish": r"\b(prawns?|shrimp|crab|lobster|shellfish)\b",
}


def allergen_evidence(allergens, dish):
    """Separate catalogue declarations from conservative name-based checks."""
    listed = set(allergens).intersection(dish["allergens"])
    inferred = {a for a in allergens if a in ALLERGEN_NAMES
                and re.search(ALLERGEN_NAMES[a], dish["name"], re.I)}
    if "egg" in allergens and dish["veg_type"] == "egg":
        inferred.add("egg")
    return {"listed": sorted(listed), "name_or_type": sorted(inferred - listed)}


def dish_display_name(name):
    return re.sub(r"(?:\s*\((?:regular|special|combo|large)\))+$", "", name, flags=re.I).strip()


def ordering_profile(profile, cart):
    effective = dict(profile)
    if cart.get("delivery_city"):
        effective.update(city=cart["delivery_city"], address=cart["delivery_address"],
                         lat=cart["delivery_lat"], lng=cart["delivery_lng"])
    effective["preferences_set"] = cart["preferences_set"]
    if cart["preferences_set"]:
        effective["diet"] = cart["order_diet"]
        effective["default_budget"] = None
        effective["order_budget"] = cart["explicit_budget"]
    return effective


def catalogue(conn, profile, filters, restaurant_id=None, *, dish_limit=5):
    if profile.get("order_preferences_required") and not profile.get("preferences_set"):
        reject("ORDER_PREFERENCES_REQUIRED")
    params = {"value": restaurant_id or profile["city"]}
    where = "r.id=:value" if restaurant_id else "r.city=:value AND r.is_open"
    restaurant_name = None
    if restaurant_id:
        restaurant_name = conn.scalar(text("SELECT name FROM restaurants WHERE id=:value"), params)
        if not restaurant_name:
            reject("RESTAURANT_NOT_FOUND", 404)
    rows = conn.execute(text(DISH_ROWS + " WHERE " + where +
                             " ORDER BY r.rating DESC, r.id, d.rating DESC, d.id"), params).mappings()
    groups = {}
    seen = set()
    for row in rows:
        eta = row["prep_minutes"] + travel_minutes(profile, row)
        if dietary_error(profile, row) or (filters.diet and not compatible(filters.diet, row)):
            continue
        names = " ".join([row["name"], row["restaurant_name"], row["cuisine"]]).casefold()
        tokens = filters.query.casefold().split()
        if any(token not in names for token in tokens) or filters.cuisine.casefold() not in row["cuisine"].casefold():
            continue
        if (profile.get("order_budget") is not None and row["price"] > profile["order_budget"]):
            continue
        if (row["restaurant_rating"] < filters.min_rating or row["spice_level"] < filters.min_spice
                or (filters.max_price is not None and row["price"] > filters.max_price)
                or (filters.max_eta_minutes is not None and eta > filters.max_eta_minutes)):
            continue
        # Catalogue variants of the same dish at one restaurant share one choice.
        key = (row["restaurant_id"], dish_display_name(row["name"]).casefold())
        if key in seen:
            continue
        seen.add(key)
        item = {key: row[key] for key in ("id", "restaurant_id", "name", "price", "veg_type", "jain_friendly",
                                          "spice_level", "allergens", "rating", "prep_minutes")}
        item["eta_minutes"] = eta
        group = groups.setdefault(row["restaurant_id"], {
            "id": row["restaurant_id"], "name": row["restaurant_name"], "cuisine": row["cuisine"],
            "rating": row["restaurant_rating"], "is_open": row["is_open"], "eta_minutes": eta,
            "matching_dishes": [],
        })
        group["eta_minutes"] = min(group["eta_minutes"], eta)
        group["matching_dishes"].append(item)
    if restaurant_id:
        return {"restaurant_id": restaurant_id, "restaurant_name": restaurant_name, "dishes": groups.get(restaurant_id, {}).get("matching_dishes", [])[:filters.limit]}
    result = list(groups.values())[:filters.limit]
    for group in result:
        group["matching_dishes"] = group["matching_dishes"][:dish_limit]
        group["eta_minutes"] = min(d["eta_minutes"] for d in group["matching_dishes"])
    return {"restaurants": result}
