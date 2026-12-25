from uuid import uuid4

from fastapi.testclient import TestClient

from app.catalogue import dish_display_name, ordering_profile
from app.chat import Turn, begin_turn, constrain_search, finish_turn
from app.security import resolve_token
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


def test_order_preferences_persist_across_orders(isolated):
    account = {"email": f"{uuid4()}@example.org", "password": "A long test password!",
               "city": "Bengaluru", "address": "Test address", "lat": 12.9716,
               "lng": 77.5946, "allergens": ["peanut"]}
    response = client.post("/api/auth/signup", json=account)
    assert response.status_code == 202
    response = client.post("/api/auth/login", json={k: account[k] for k in ("email", "password")})
    assert response.status_code == 200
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
    owner = resolve_token(response.json()["token"])
    cid, lease, _, context, _ = begin_turn(owner, Turn(message="Make it two"))
    assert context["profile"]["diet"] == "veg" and context["order_budget"] == 500
    assert [(line["id"], line["quantity"]) for line in context["current_cart"]] == [("D0001", 1)]
    finish_turn(cid, lease, "Test reply", [], None, None)
    preview = call("POST", "/orders/preview", {"max_total": 400})
    assert preview["max_total"] == 400
    call("POST", "/orders", {"confirmation_id": preview["confirmation_id"]})
    login = client.post("/api/auth/login", json={k: account[k] for k in ("email", "password")})
    headers["Authorization"] = "Bearer " + login.json()["token"]
    cart = call("GET", "/cart")
    assert cart["preferences_set"] and cart["order_diet"] == "veg"
    assert cart["max_total"] == 500 and not cart["items"]
    assert call("GET", "/restaurants?query=dosa")["restaurants"]
    call("PATCH", "/cart/preferences", {"diet": "nonveg", "max_total": None})
    call("POST", "/cart/items", {"dish_id": "D0001", "max_total": 400})
    second = call("POST", "/orders/preview")
    call("POST", "/orders", {"confirmation_id": second["confirmation_id"]})
    cart = call("GET", "/cart")
    assert cart["preferences_set"] and cart["order_diet"] == "nonveg"
    assert cart["max_total"] is None


def test_spicy_search_constraints():
    assert constrain_search("Show me spicy food", "search_restaurants", {"query": "spicy food"}) == {
        "query": "", "min_spice": 3
    }
    assert constrain_search("spicy dosa", "get_menu", {"query": "spicy dosa"}) == {
        "query": "dosa", "min_spice": 3
    }
    assert "min_spice" not in constrain_search("something less spicy", "search_restaurants", {})
