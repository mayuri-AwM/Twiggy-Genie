"""Smoke test a running backend. Creates two evaluator users and one simulated order."""
import argparse
import asyncio
import httpx
import os
from app.mcp_client import connect


async def run(base):
    async with httpx.AsyncClient(base_url=base, timeout=45) as api:
        assert (await api.post("/mcp")).status_code == 401
        async def token():
            res = await api.post("/api/eval/token", headers={"X-Eval-Key": os.environ["EVAL_API_KEY"]}, json=dict(city="Bengaluru", diet="veg", allergens=["peanut"], budget=800))
            res.raise_for_status()
            return res.json()["token"]
        first, second = await token(), await token()
    async with connect(first, base+"/mcp") as client:
        tools = (await client.list_tools()).tools
        assert all(t.output_schema and t.input_schema for t in tools)
        print("Discovered", len(tools), "typed tools")
        async def call(name, args=None):
            result = await client.call_tool(name, args or {})
            assert not result.is_error, (name, result.content)
            return result.structured_content
        await call("search_restaurants", {"query":"dosa"})
        await call("get_menu", {"restaurant_id":"R001"})
        await call("add_to_cart", {"dish_id":"D0001"})
        assert (await call("view_cart"))["total"] == 343
        preview = await call("preview_order")
        assert (await client.call_tool("place_order", {})).is_error
        args = {"confirmation_id":preview["confirmation_id"]}
        async with connect(second, base+"/mcp") as other:
            assert (await other.call_tool("place_order", args)).is_error
        placed = await call("place_order", args)
        assert (await client.call_tool("place_order", args)).is_error
        order = {"order_id":placed["order_id"]}
        await call("track_order", order)
        assert (await call("cancel_order", order))["status"] == "CANCELLED"
        print("MCP ordering, isolation, replay protection and cancellation passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", default="http://127.0.0.1:8000", nargs="?")
    asyncio.run(run(parser.parse_args().base.rstrip("/")))
