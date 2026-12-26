from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.catalogue import compatible, travel_minutes
from app.commerce import STAGES, order_view
from app.main import app

client = TestClient(app)


def user(budget=10000):
    result = client.post("/api/eval/token", headers={"X-Eval-Key": "test-evaluator-key-only-" * 2}, json={"diet": "veg", "city": "Bengaluru",
                         "allergens": ["peanuts"], "budget": budget})
    return {"Authorization": "Bearer " + result.json()["token"]}


def send(method, path, owner, body=None, status=200):
    response = client.request(method, "/api/" + path, headers=owner, json=body)
    assert response.status_code == status, response.text
    return response.json()


def test_search_and_guarded_edits(isolated):
    owner = user(800)
    matches = send("GET", "restaurants?query=dosa&max_price=350&min_rating=3&max_eta_minutes=100", owner)
    assert matches["restaurants"]
    for restaurant in matches["restaurants"]:
        assert restaurant["is_open"] and restaurant["rating"] >= 3
        for dish in restaurant["matching_dishes"]:
            assert dish["price"] <= 350 and dish["veg_type"] == "veg"
            assert "peanut" not in dish["allergens"] and dish["eta_minutes"] <= 100
    menu = send("GET", "restaurants/R001/menu", owner)["dishes"]
    assert "D0001" in {d["id"] for d in menu}
    send("POST", "cart/items", owner, {"dish_id": "D0001", "max_total": 700})
    mixed = send("POST", "cart/items", owner, {"dish_id": "D0151"})
    assert len({item["restaurant_id"] for item in mixed["items"]}) == 2
    send("DELETE", "cart/items/D0151", owner)
    for dish, code in [("D0002", "DIET_VIOLATION"), ("D0010", "ALLERGEN_BLOCKED")]:
        err = send("POST", "cart/items/D0001/swap", owner, {"replacement_dish_id": dish}, 409)
        assert err["detail"]["code"] == code
    send("POST", "cart/items", owner, {"dish_id": "D0001", "quantity": -1}, 422)
    send("PATCH", "cart/items/D0001", owner, {"quantity": 3}, 409)
    assert send("GET", "cart", owner)["total"] == 343
    assert send("PATCH", "cart/items/D0001", owner, {"quantity": 2})["total"] == 686
    assert send("POST", "cart/items/D0001/swap", owner, {"replacement_dish_id": "D0005"})["total"] == 572
    assert send("DELETE", "cart/items/D0005", owner)["items"] == []


def test_preview_rechecks_and_atomic_placement(isolated):
    owner, other = user(), user()
    send("POST", "cart/items", owner, {"dish_id": "D0001"})
    def preview():
        return {"confirmation_id": send("POST", "orders/preview", owner)["confirmation_id"]}
    send("POST", "orders", owner, {}, 422)
    stale = preview()
    send("PATCH", "cart/items/D0001", owner, {"quantity": 2})
    send("POST", "orders", owner, stale, 409)
    expired = preview()
    isolated.execute(text("UPDATE order_previews SET expires_at=now() WHERE id=:id"), {"id": expired["confirmation_id"]})
    send("POST", "orders", owner, expired, 409)
    live = preview()
    send("POST", "orders", other, live, 409)
    isolated.execute(text("UPDATE restaurants SET is_open=false WHERE id='R001'"))
    assert send("POST", "orders", owner, live, 409)["detail"]["code"] == "CLOSED_RESTAURANT"
    send("POST", "cart/items", owner, {"dish_id": "D0001"}, 409)
    isolated.execute(text("UPDATE restaurants SET is_open=true WHERE id='R001'"))
    placed = send("POST", "orders", owner, live)
    send("POST", "orders", owner, live, 409)
    assert send("GET", "cart", owner)["total"] == 0
    path = "orders/" + placed["order_id"]
    assert send("GET", path, owner)["items"][0]["quantity"] == 2
    send("GET", path, other, status=404)
    send("POST", path + "/cancel", other, status=404)
    assert send("GET", "orders", other)["orders"] == []
    assert send("POST", path + "/cancel", owner)["status"] == "CANCELLED"


def test_high_value_order(isolated):
    owner = user()
    send("POST", "cart/items", owner, {"dish_id": "D0001", "quantity": 6})
    first = send("POST", "orders/preview", owner)
    second = send("POST", "orders", owner, {"confirmation_id": first["confirmation_id"]})
    assert second["status"] == "CONFIRM_AGAIN" and second["confirmation_id"] != first["confirmation_id"]
    assert send("GET", "orders", owner)["orders"] == []
    send("POST", "orders", owner, {"confirmation_id": first["confirmation_id"]}, 409)
    placed = send("POST", "orders", owner, {"confirmation_id": second["confirmation_id"]})
    assert placed["total"] == 2058
    isolated.execute(text("UPDATE orders SET created_at=clock_timestamp()-interval '46 seconds' WHERE id=:id"), {"id": placed["order_id"]})
    path = "orders/" + placed["order_id"]
    assert send("GET", path, owner)["status"] == "OUT_FOR_DELIVERY"
    send("POST", path + "/cancel", owner, status=409)


def test_simulator_eta_and_diets():
    now = datetime.now(timezone.utc)
    row = dict(id=uuid4(), restaurant_id="R001", total=1, delivery_eta=now, created_at=now, cancelled_at=None)
    for index, status in enumerate(STAGES):
        assert order_view({**row, "as_of": now + timedelta(seconds=index*15)})["status"] == status
    assert travel_minutes({"lat": 0, "lng": 0}, {"lat": 0, "lng": 1}) == 334
    assert compatible("eggetarian", {"veg_type": "egg"})
    assert not compatible("jain", {"veg_type": "veg", "jain_friendly": False})


def test_mixed_restaurants_place_separate_orders(isolated):
    owner = user()
    send("POST", "cart/items", owner, {"dish_id": "D0001"})
    cart = send("POST", "cart/items", owner, {"dish_id": "D0151"})
    preview = send("POST", "orders/preview", owner)
    result = send("POST", "orders", owner, {"confirmation_id": preview["confirmation_id"]})
    assert len(result["order_ids"]) == 2
    orders = [send("GET", "orders/" + identifier, owner) for identifier in result["order_ids"]]
    assert len({order["restaurant_id"] for order in orders}) == 2
    assert sum(order["total"] for order in orders) == cart["total"]
    assert send("GET", "cart", owner)["items"] == []
