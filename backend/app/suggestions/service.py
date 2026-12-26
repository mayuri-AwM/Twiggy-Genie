from datetime import datetime, timedelta, timezone
from threading import Lock
from time import monotonic

import httpx
from pydantic import BaseModel
from sqlalchemy import text

from app.catalogue import Filters, catalogue, dish_display_name
from app.commerce_api import current_profile
from app.mcp_models import Dish
from app.profile_types import CENTERS

IST = timezone(timedelta(hours=5, minutes=30))
_cache = {}
_locks = {city: Lock() for city in CENTERS}


class Weather(BaseModel):
    temperature: float
    condition: str


class Pick(Dish):
    restaurant: str
    usual: bool
    reason: str


class Suggestions(BaseModel):
    city: str
    time_period: str
    weather: Weather | None
    suggestions: list[Pick]


def weather(city):
    # Only shared city centers leave the server. Cache failures briefly as well.
    with _locks[city]:
        expiry, result = _cache.get(city, (0, None))
        if expiry > monotonic():
            return result
        lat, lng = CENTERS[city]
        try:
            response = httpx.get("https://api.open-meteo.com/v1/forecast", timeout=2,
                                 params={"latitude":lat,"longitude":lng,
                                         "current":"temperature_2m,weather_code"})
            response.raise_for_status()
            current = response.json()["current"]
            temp, code = float(current["temperature_2m"]), int(current["weather_code"])
            condition = ("Rainy" if code >= 51 else "Hot" if temp >= 30 else "Cool" if temp < 20
                         else "Cloudy" if code >= 2 else "Clear")
            result = Weather(temperature=round(temp,1), condition=condition)
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            result = None
        _cache[city] = (monotonic() + (900 if result else 90), result)
        return result


def recommend(conn, owner, conditions, hour=None):
    profile = current_profile(conn, owner)
    hour = datetime.now(IST).hour if hour is None else hour
    period = ("Morning" if 5 <= hour < 12 else "Afternoon" if 12 <= hour < 16 else
              "Evening" if 16 <= hour < 20 else "Night")
    meals = {"Morning":("dosa","idli","poha","paratha","upma"), "Afternoon":("rice","thali","biryani","dal"),
             "Evening":("chaat","samosa","sandwich","roll","pav"), "Night":("curry","biryani","paneer","dal","roti")}
    climate = {"Rainy":("pakora","samosa","pav","soup","chai"), "Cool":("curry","soup","masala","dal"),
               "Hot":("curd","lassi","salad","lemon","juice","raita")}
    typical = climate.get(conditions.condition, ()) if conditions else ()
    past = set(conn.scalars(text("""
        SELECT DISTINCT i.dish_id FROM order_items i JOIN orders o ON o.id=i.order_id
        WHERE o.user_id=:u AND o.cancelled_at IS NULL AND o.created_at<=now()-interval '60 seconds'
        AND NOT EXISTS (SELECT 1 FROM group_orders g WHERE g.order_id=o.id)
    """), {"u":owner}))
    cart = conn.execute(text("""SELECT d.restaurant_id,sum(d.price*i.quantity) AS total FROM carts c
        JOIN cart_items i ON i.cart_id=c.id JOIN dishes d ON d.id=i.dish_id
        WHERE c.user_id=:u GROUP BY d.restaurant_id"""), {"u":owner}).mappings().first()
    cap = profile.get("order_budget", profile["default_budget"])
    remaining = None if cap is None else int(cap) - (cart["total"] if cart else 0)
    picks = []
    groups = catalogue(conn,profile,Filters(limit=100),dish_limit=25)["restaurants"]
    for r in groups:
        if cart and cart["restaurant_id"] != r["id"]:
            continue
        for d in r["matching_dishes"]:
            if remaining is not None and d["price"] > remaining:
                continue
            name = dish_display_name(d["name"])
            usual = d["id"] in past
            seasonal = any(word in name.casefold() for word in typical)
            timely = any(word in name.casefold() for word in meals[period])
            reason = ("Ordered before" if usual else f"{conditions.condition} weather pick" if seasonal
                      else f"{period} pick" if timely else "Fits your preferences")
            score = 5*usual + 3*seasonal + 2*timely + d["rating"]/5
            picks.append((score, Pick(**{**d, "name":name}, restaurant=r["name"],usual=usual,reason=reason)))
    unique = {}
    for _, pick in sorted(picks,key=lambda pair:-pair[0]):
        unique.setdefault(pick.name.casefold(),pick)
    return Suggestions(city=profile["city"],time_period=period,weather=conditions,
                       suggestions=list(unique.values())[:5])
