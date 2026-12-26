from fastapi import APIRouter
from sqlalchemy import text

from app import auth_api
from app.commerce_api import Owner
from .service import recommend, weather, Suggestions, Weather

router = APIRouter(prefix="/api", tags=["Recommendations"])


@router.get("/context/weather")
def city_weather(owner: Owner) -> Weather | None:
    with auth_api.engine().connect() as conn:
        city = conn.scalar(text("SELECT city FROM profiles WHERE user_id=:u"), {"u":owner})
    return weather(city)


@router.get("/suggestions")
def suggestions(owner: Owner) -> Suggestions:
    conditions = city_weather(owner)
    with auth_api.engine().connect() as conn:
        return recommend(conn,owner,conditions)
