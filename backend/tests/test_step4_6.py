import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from google.genai import types

from app import chat
from app.main import app
from app import mcp_client
from app.mcp_client import connect


http = TestClient(app)


def token():
    response = http.post(
        "/api/eval/token",
        json={"diet": "veg", "city": "Bengaluru", "allergens": ["peanut"], "budget": 800},
    )
    assert response.status_code == 200, response.text
    return response.json()["token"]


def test_mcp_requires_auth_and_discovers_typed_tools(isolated, monkeypatch):
    assert http.post("/mcp").status_code == 401
    bearer = token()
    def asgi_client(**kwargs):
        return httpx.AsyncClient(
            base_url="http://testserver",
            transport=httpx.ASGITransport(app=app),
            **kwargs,
        )
    monkeypatch.setattr(mcp_client.httpx2, "AsyncClient", asgi_client)

    async def discover():
        async with app.router.lifespan_context(app):
            async with connect(bearer, "http://testserver/mcp") as client:
                tools = (await client.list_tools()).tools
                by_name = {tool.name: tool for tool in tools}
                expected = {
                    "search_restaurants", "get_menu", "add_to_cart", "update_cart",
                    "swap_dish", "remove_from_cart", "view_cart", "preview_order",
                    "place_order", "track_order", "cancel_order", "build_meal_combo",
                    "add_combo", "set_order_preferences", "create_group_order",
                    "view_group_cart", "get_contextual_suggestions",
                }
                assert expected <= by_name.keys()
                for name in expected:
                    assert by_name[name].input_schema
                    assert by_name[name].output_schema
                monkeypatch.setattr("app.suggestions.api.weather", lambda city: None)
                picks = await client.call_tool("get_contextual_suggestions", {})
                assert not picks.is_error and picks.structured_content["suggestions"]
                group = await client.call_tool("create_group_order", {"restaurant_id": "R001", "name": "Friday"})
                assert not group.is_error
                view = await client.call_tool("view_group_cart", {"group_id": group.structured_content["id"]})
                assert not view.is_error and view.structured_content["host"]
                cart = await client.call_tool("view_cart", {})
                assert not cart.is_error
                assert cart.structured_content["items"] == []
                missing = await client.call_tool("cancel_order", {"order_id": str(uuid4())})
                assert missing.is_error
                assert "ORDER_NOT_FOUND" in missing.content[0].text
                assert "same bearer token" in missing.content[0].text

                added = await client.call_tool("add_to_cart", {"dish_id": "D0001"})
                assert not added.is_error
                preview = await client.call_tool("preview_order", {})
                assert not preview.is_error
                placed = await client.call_tool("place_order", {
                    "confirmation_id": preview.structured_content["confirmation_id"]
                })
                assert not placed.is_error
                order_id = placed.structured_content["order_id"]
                cancelled = await client.call_tool("cancel_order", {"order_id": order_id})
                assert not cancelled.is_error
                assert cancelled.structured_content["status"] == "CANCELLED"

    asyncio.run(discover())


def _chunk(*parts):
    return SimpleNamespace(
        usage_metadata=None,
        candidates=[SimpleNamespace(content=SimpleNamespace(parts=list(parts)))],
    )


def test_chat_streams_preview_then_places_only_on_explicit_yes(monkeypatch):
    preview_id = str(uuid4())
    order_id = str(uuid4())
    calls = []

    class FakeMcp:
        async def list_tools(self):
            return SimpleNamespace(tools=[
                SimpleNamespace(name="preview_order", description="preview", input_schema={"type": "object"})
            ])

        async def call_tool(self, name, args):
            calls.append((name, args))
            result = (
                {"confirmation_id": preview_id, "items": [{"quantity": 1, "name": "Dosa"}],
                 "total": 100, "eta_minutes": 20}
                if name == "preview_order"
                else {"order_id": order_id, "status": "PLACED"}
            )
            return SimpleNamespace(is_error=False, structured_content=result, content=[])

    @asynccontextmanager
    async def fake_connect(*args, **kwargs):
        yield FakeMcp()

    class FakeModels:
        async def generate_content_stream(self, **kwargs):
            part = types.Part(function_call=types.FunctionCall(name="preview_order", args={}))
            async def stream():
                yield _chunk(part)
            return stream()

    class FakeGemini:
        def __init__(self, **kwargs):
            self.aio = self
            self.models = FakeModels()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

    monkeypatch.setattr(chat, "Settings", lambda: SimpleNamespace(
        gemini_api_key=SimpleNamespace(get_secret_value=lambda: "test-key"),
        llm_model="test-model",
    ))
    monkeypatch.setattr(chat, "connect", fake_connect)
    monkeypatch.setattr(chat.genai, "Client", FakeGemini)
    monkeypatch.setattr(chat, "finish_turn", lambda *args: None)

    first = chat.Turn(conversation_id=None, message="Find dinner and preview it")
    first_state = (uuid4(), uuid4(), None, {"history": []}, None)
    preview_events = asyncio.run(_collect(chat.answer(first, "token", first_state, uuid4())))
    assert [e["type"] for e in preview_events][-1] == "done"
    assert any(e["type"] == "tool_start" and e["name"] == "preview_order" for e in preview_events)
    assert any(e["type"] == "message_delta" and "Confirm this order?" in e["text"] for e in preview_events)
    assert calls[0][0] == "preview_order"

    calls.clear()
    confirm = chat.Turn(conversation_id=first_state[0], message="yes")
    confirm_state = (first_state[0], uuid4(), preview_id, {"history": []}, None)
    confirm_events = asyncio.run(_collect(chat.answer(confirm, "token", confirm_state, uuid4())))
    assert calls == [("place_order", {"confirmation_id": preview_id})]
    assert any(e.get("result", {}).get("order_id") == order_id for e in confirm_events)
    assert [e["type"] for e in confirm_events][-1] == "done"


async def _collect(stream):
    values = []
    async for frame in stream:
        assert frame.startswith("data: ")
        import json
        values.append(json.loads(frame[6:]))
    return values


def test_order_status_sse_emits_changes_and_stops_at_terminal(monkeypatch):
    statuses = iter(["PLACED", "ACCEPTED", "DELIVERED"])

    def current_order(*args, **kwargs):
        return {"order_id": str(args[-1]), "status": next(statuses)}

    async def immediate(function, *args):
        return function(*args)

    async def no_wait(_):
        return None

    from contextlib import nullcontext

    class FakeEngine:
        def begin(self):
            return nullcontext(None)

    monkeypatch.setattr(chat.auth_api, "engine", lambda: FakeEngine())
    monkeypatch.setattr(chat, "order", current_order)
    monkeypatch.setattr(chat, "run_in_threadpool", immediate)
    monkeypatch.setattr(chat.asyncio, "sleep", no_wait)

    async def collect():
        response = await chat.tracking(uuid4(), uuid4())
        return [frame async for frame in response.body_iterator]

    frames = asyncio.run(collect())
    assert len(frames) == 3
    assert ['"status": "PLACED"', '"status": "ACCEPTED"', '"status": "DELIVERED"'] == [
        next(fragment for fragment in ['"status": "PLACED"', '"status": "ACCEPTED"', '"status": "DELIVERED"']
             if fragment in frame)
        for frame in frames
    ]




