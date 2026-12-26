from app.catalogue import ordering_profile


def test_cart_delivery_override_keeps_home_profile_unchanged():
    home = {"city": "Pune", "address": "Home", "lat": 18.52, "lng": 73.85, "diet": "veg"}
    cart = {"delivery_city": "Mumbai", "delivery_address": "Friend", "delivery_lat": 19.07,
            "delivery_lng": 72.87, "preferences_set": False, "explicit_budget": None}
    result = ordering_profile(home, cart)
    assert (result["city"], result["address"], result["lat"]) == ("Mumbai", "Friend", 19.07)
    assert home["city"] == "Pune" and home["address"] == "Home"
