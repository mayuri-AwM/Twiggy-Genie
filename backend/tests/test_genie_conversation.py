import asyncio
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

from app import chat
from app.catalogue import allergen_evidence, dietary_error


def test_conversational_spicy_and_named_requests():
    for phrase in ["I'm feeling something to eat spicy", "I'm feeling to eat something spicy",
                   "I want something spicy", "Suggest spicy food"]:
        assert chat.simple_food_request(phrase) == ("spicy", [], False)
    assert chat.simple_food_request("add vada pav") == ("named", ["vada pav"], True)
    assert chat.simple_food_request("add kathi roll") == ("named", ["kathi roll"], True)
    assert chat.simple_food_request("add vada pav without peanuts") is None
    assert chat.simple_food_request("why does chole bhature contain dairy")[0] == "explain"
    assert chat.matches_food("kathi roll", "Chicken Kathi Roll (Large)")
    assert chat.requested_quantity("add two vada pav") == 2
    assert not chat.safe_tool_name("swap_dish", "add vada pav")
    assert not chat.safe_tool_name("remove_from_cart", "add vada pav")


def test_allergen_evidence_distinguishes_labels_from_name_checks():
    chole = {"name": "Chole Bhature", "allergens": ["gluten"], "veg_type": "veg", "jain_friendly": False}
    assert allergen_evidence(["dairy"], chole) == {"listed": [], "name_or_type": []}
    assert dietary_error({"diet": "veg", "allergens": ["dairy"]}, chole) is None
    paneer = {**chole, "name": "Paneer Roll"}
    assert allergen_evidence(["dairy"], paneer)["name_or_type"] == ["dairy"]
    assert allergen_evidence(["gluten"], chole)["listed"] == ["gluten"]


def test_chat_adds_without_swapping_existing_items(monkeypatch):
    calls = []
    dishes = {"kathi roll": ("D0114", "Chicken Kathi Roll", "R005"),
              "vada pav": ("D0102", "Vada Pav", "R005")}

    class Client:
        async def call_tool(self, name, args):
            calls.append((name, args))
            if name == "search_restaurants":
                key = args["query"]
                identifier, title, restaurant = dishes[key]
                result = {"restaurants": [{"id": restaurant, "name": "Test restaurant", "rating": 4,
                          "matching_dishes": [{"id": identifier, "name": title, "rating": 4, "price": 100}]}]}
            else:
                result = {"items": []}
            return SimpleNamespace(is_error=False, structured_content=result, content=[])

    @asynccontextmanager
    async def connect(*args):
        yield Client()

    monkeypatch.setattr(chat, "connect", connect)
    monkeypatch.setattr(chat, "dish_evidence", lambda *args: None)
    monkeypatch.setattr(chat, "finish_turn", lambda *args: None)

    async def collect(message, items):
        state = (uuid4(), uuid4(), None, {"current_cart": items}, None)
        events = [json.loads(e[6:]) async for e in chat.answer(chat.Turn(message=message), "token", state, uuid4())]
        return events

    asyncio.run(collect("add kathi roll", []))
    events = asyncio.run(collect("add vada pav", [{"id": "D0114", "restaurant_id": "R005"}]))
    assert [(n, a["dish_id"]) for n, a in calls if n == "add_to_cart"] == [
        ("add_to_cart", "D0114"), ("add_to_cart", "D0102")]
    assert not any(n == "swap_dish" for n, _ in calls)
    assert any(e["type"] == "tool_result" and e["name"] == "add_to_cart" for e in events)
