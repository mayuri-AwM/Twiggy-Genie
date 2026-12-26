import pytest
from fastapi import HTTPException
from app.coverage import supported_city, validate_location


@pytest.mark.parametrize("lat,lng,city", [
    (18.5204, 73.8567, "Pune"),
    (12.9716, 77.5946, "Bengaluru"),
    (34.0837, 74.7973, None),
    (19.076, 72.8777, "Mumbai"),
])
def test_supported_city(lat, lng, city):
    assert supported_city(lat, lng) == city


def test_reject_mismatched_and_unserved():
    with pytest.raises(HTTPException) as mismatch:
        validate_location("Bengaluru", 18.5204, 73.8567)
    assert mismatch.value.detail["detected_city"] == "Pune"
    with pytest.raises(HTTPException) as unsupported:
        validate_location("Pune", 34.0837, 74.7973)
    assert unsupported.value.detail["code"] == "LOCATION_NOT_SERVED"
    validate_location("Pune", 18.5204, 73.8567)
