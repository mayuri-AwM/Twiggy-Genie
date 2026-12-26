"""Exercise all 17 MCP tools with an isolated evaluator. Creates simulated orders and a group."""
import argparse
import asyncio
import json
import httpx
from app.mcp_client import connect

EXPECTED = {
    "search_restaurants", "get_menu", "set_order_preferences", "add_to_cart",
    "update_cart", "swap_dish", "remove_from_cart", "view_cart", "preview_order",
    "place_order", "track_order", "cancel_order", "build_meal_combo", "add_combo",
    "get_contextual_suggestions", "create_group_order", "view_group_cart",
}

async def run(base):
    async with httpx.AsyncClient(timeout=90) as http:
        response = await http.post(base + "/api/eval/token", json={
            "city": "Pune", "diet": "veg", "allergens": ["peanut"], "budget": 1500})
        response.raise_for_status()
        token = response.json()["token"]
    seen = set()
    async with connect(token, base + "/mcp") as client:
        tools = (await client.list_tools()).tools
        assert {tool.name for tool in tools} == EXPECTED, "Unexpected tool list"
        assert all(tool.input_schema and tool.output_schema for tool in tools), "Missing schemas"
        print("Discovered 17 typed tools", flush=True)
        async def call(tool_name, **args):
            result = await client.call_tool(tool_name, args)
            if result.is_error:
                raise RuntimeError(f"{tool_name}: {result.content}")
            seen.add(tool_name)
            print("PASS", tool_name, flush=True)
            return result.structured_content
        await call("set_order_preferences", diet="veg", max_total=1500)
        results = await call("search_restaurants", limit=10)
        restaurant = next(r for r in results["restaurants"] if len(r["matching_dishes"]) >= 2)
        menu = await call("get_menu", restaurant_id=restaurant["id"])
        dishes = [d for d in menu["dishes"] if d["price"] <= 500]
        assert len(dishes) >= 2, "Need two compatible dishes in menu"
        first, second = dishes[:2]
        await call("add_to_cart", dish_id=first["id"], quantity=1)
        await call("update_cart", dish_id=first["id"], quantity=2)
        await call("swap_dish", dish_id=first["id"], replacement_dish_id=second["id"])
        await call("remove_from_cart", dish_id=second["id"])
        await call("add_to_cart", dish_id=first["id"], quantity=1)
        cart = await call("view_cart")
        assert cart["items"] and not cart["warnings"], "Cart validation failed"
        preview = await call("preview_order")
        placed = await call("place_order", confirmation_id=preview["confirmation_id"])
        order_id = placed["order_id"]
        await call("track_order", order_id=order_id)
        cancelled = await call("cancel_order", order_id=order_id)
        assert cancelled["status"] == "CANCELLED"
        combos = await call("build_meal_combo", max_total=1500, quantity_each=1)
        assert combos["combos"], "No compatible combo returned"
        combo = combos["combos"][0]
        await call("add_combo", first_dish_id=combo["dishes"][0]["id"],
                   second_dish_id=combo["dishes"][1]["id"], quantity_each=1, max_total=1500)
        await call("get_contextual_suggestions")
        group = await call("create_group_order", name="MCP verification",
                           restaurant_id=restaurant["id"], budget=1500)
        await call("view_group_cart", group_id=group["id"])
    assert seen == EXPECTED
    print("All 17 MCP tools executed successfully.", flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    asyncio.run(run(parser.parse_args().base.rstrip("/")))

