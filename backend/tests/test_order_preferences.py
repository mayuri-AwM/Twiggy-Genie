from uuid import uuid4

from fastapi.testclient import TestClient

from app.catalogue import dish_display_name, ordering_profile
from app.chat import constrain_search
from app.main import app


client = TestClient(app)


def test_dish_names_and_order_preferences():
    assert dish_display_name("Gulab Jamun (Large)") == "Gulab Jamun"
    assert dish_display_name("Veg Thali (Coastal) (Combo)") == "Veg Thali (Coastal)"
    profile = ordering_profile({"diet": "veg", "default_budget": 500},
                               {"preferences_set": True, "order_diet": "nonveg", "explicit_budget": 300})
    assert profile["diet"] == "nonveg"
    assert profile["order_budget"] == 300
    assert profile["default_budget"] is None


def test_order_preferences_filter_and_reset(isolated):
    account = {"email": f"{uuid4()}@example.org", "password": "A long test password!",
               "city": "Bengaluru", "address": "Test address", "lat": 12.9716,
               "lng": 77.5946, "allergens": ["peanut"]}
    response = client.post("/api/auth/signup", json=account)
    assert response.status_code == 201
    headers = {"Authorization": "Bearer " + response.json()["token"]}
    def call(method, path, data=None, status=200):
        response = client.request(method, "/api" + path, headers=headers, json=data)
        assert response.status_code == status, response.text
        return response.json()

    assert call("GET", "/restaurants", status=409)["detail"]["code"] == "ORDER_PREFERENCES_REQUIRED"
    call("POST", "/cart/items", {"dish_id": "D0001"}, status=409)
    prefs = call("PATCH", "/cart/preferences", {"diet": "veg", "max_total": 500})
    assert prefs["preferences_set"] and prefs["order_diet"] == "veg"
    groups = call("GET", "/restaurants?query=Gulab%20Jamun&limit=25")["restaurants"]
    for restaurant in groups:
        names = [dish_display_name(d["name"]).casefold() for d in restaurant["matching_dishes"]]
        assert len(names) == len(set(names))
    assert not call("GET", "/restaurants?query=Gulab%20Jamun&min_spice=3")["restaurants"]
    call("POST", "/cart/items", {"dish_id": "D0001"})
    call("PATCH", "/cart/preferences", {"diet": "veg", "max_total": 100})
    assert call("GET", "/cart")["warnings"] == ["BUDGET_EXCEEDED"]
    call("POST", "/orders/preview", status=409)
    call("PATCH", "/cart/preferences", {"diet": "veg", "max_total": 500})
    preview = call("POST", "/orders/preview")
    call("POST", "/orders", {"confirmation_id": preview["confirmation_id"]})
    assert not call("GET", "/cart")["preferences_set"]


def test_spicy_search_constraints():
    assert constrain_search("Show me spicy food", "search_restaurants", {"query": "spicy food"}) == {
        "query": "", "min_spice": 3
    }
    assert constrain_search("spicy dosa", "get_menu", {"query": "spicy dosa"}) == {
        "query": "dosa", "min_spice": 3
    }
    assert "min_spice" not in constrain_search("something less spicy", "search_restaurants", {})
