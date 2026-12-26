"""Approximate service areas around the catalogue city centers."""
from math import asin, cos, radians, sin, sqrt

from app.profile_types import CENTERS

SERVICE_RADIUS_KM = 60


def distance_km(lat, lng, center):
    a, b, c, d = map(radians, (lat, lng, *center))
    h = sin((c-a)/2)**2 + cos(a)*cos(c)*sin((d-b)/2)**2
    return 12742 * asin(sqrt(min(1, max(0, h))))


def supported_city(lat, lng):
    distance, city = min((distance_km(lat, lng, center), city) for city, center in CENTERS.items())
    return city if distance <= SERVICE_RADIUS_KM else None


def validate_location(city, lat, lng):
    from fastapi import HTTPException
    detected = supported_city(lat, lng)
    if detected is None:
        raise HTTPException(422, {"code": "LOCATION_NOT_SERVED", "cities": list(CENTERS)})
    if detected != city:
        raise HTTPException(422, {"code": "CITY_COORDINATES_MISMATCH", "detected_city": detected})
