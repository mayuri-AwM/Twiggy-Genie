from contextvars import ContextVar
from itertools import combinations
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import HTTPException
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from app import auth_api
from app.catalogue import Filters, catalogue
from app.commerce import Cart, order
from app.commerce_api import Quantity, Cap, DishId, current_profile
from app.config import Settings
from app.mcp_models import Basket, Combos, Menu, Order, Placement, Preview, Results
from app.profile_types import Diet
from app.groups import models as groups, service as shared
from app.suggestions.api import suggestions
from app.suggestions.service import Suggestions

owner_context = ContextVar("mcp_owner")
server = MCPServer("Twiggy Genie", log_level=None)


async def commerce(model, operation):
    def execute():
        try:
            with auth_api.engine().begin() as conn:
                return model.model_validate(operation(conn, owner_context.get()))
        except HTTPException as exc:
            code = exc.detail.get("code", "REJECTED") if isinstance(exc.detail, dict) else "REJECTED"
            guidance = {
                "ORDER_NOT_FOUND": "Order not found for this account. Use the same bearer token that placed the order.",
                "CANCELLATION_WINDOW_CLOSED": "This order is already out for delivery or delivered and cannot be cancelled.",
                "INVALID_CONFIRMATION": "Preview the order again using the same account before placing it.",
            }.get(code, "The request was rejected.")
            raise ToolError(f"{code}: {guidance}") from None
        except SQLAlchemyError:
            raise ToolError("DATABASE_UNAVAILABLE: Please try again later.") from None
    return await run_in_threadpool(execute)


@server.tool()
async def search_restaurants(query: str = "", cuisine: str = "", diet: Diet | None = None,
                             max_price: int | None = None, min_rating: float = 0,
                             min_spice: int = 0, max_eta_minutes: int | None = None,
                             limit: int = 5) -> Results:
    """Find open restaurants in the delivery city and compatible dishes."""
    filters = Filters(**locals())
    return await commerce(Results, lambda c, u: catalogue(c, current_profile(c, u), filters))


@server.tool()
async def get_menu(restaurant_id: str, query: str = "", max_price: int | None = None, limit: int = 25, min_spice: int = 0) -> Menu:
    """Read compatible dishes with original IDs, prices and estimated arrival."""
    return await commerce(Menu, lambda c, u: catalogue(c, current_profile(c, u),
                          Filters(query=query, max_price=max_price, limit=limit, min_spice=min_spice), restaurant_id))


@server.tool()
async def add_to_cart(dish_id: DishId, quantity: Quantity = 1, max_total: Cap | None = None) -> Basket:
    """Add a dish. Pass the user's explicit total budget to enforce it."""
    return await commerce(Basket, lambda c, u: Cart(c, u).change("add", dish_id, quantity, cap=max_total))


@server.tool()
async def update_cart(dish_id: DishId, quantity: Quantity) -> Basket:
    """Set absolute quantity of an existing dish."""
    return await commerce(Basket, lambda c, u: Cart(c, u).change("set", dish_id, quantity))


@server.tool()
async def swap_dish(dish_id: DishId, replacement_dish_id: DishId) -> Basket:
    """Replace a line atomically, preserving its quantity."""
    return await commerce(Basket, lambda c, u: Cart(c, u).change("swap", dish_id, replacement=replacement_dish_id))


@server.tool()
async def remove_from_cart(dish_id: DishId) -> Basket:
    """Remove an existing cart line."""
    return await commerce(Basket, lambda c, u: Cart(c, u).change("remove", dish_id))


@server.tool()
async def set_order_preferences(diet: Diet, max_total: Cap | None) -> Basket:
    """Save the user's chosen diet and budget until changed. Use null for no budget limit."""
    return await commerce(Basket, lambda c, u: Cart(c, u).preferences(diet, max_total))


@server.tool()
async def view_cart() -> Basket:
    """Read current items, total and warnings."""
    return await commerce(Basket, lambda c, u: Cart(c, u).snapshot(False))


@server.tool()
async def preview_order(max_total: Cap | None = None) -> Preview:
    """Generate the current itemized preview and expiring confirmation ID."""
    return await commerce(Preview, lambda c, u: Cart(c, u).preview(max_total))


@server.tool()
async def place_order(confirmation_id: UUID) -> Placement:
    """After explicit approval, consume the current confirmation. CONFIRM_AGAIN requires a fresh yes."""
    return await commerce(Placement, lambda c, u: Cart(c, u).place(confirmation_id))


@server.tool()
async def track_order(order_id: UUID) -> Order:
    """Track the caller's order."""
    return await commerce(Order, lambda c, u: order(c, u, order_id))


@server.tool()
async def cancel_order(order_id: UUID) -> Order:
    """Cancel an owned order within the cancellation window."""
    return await commerce(Order, lambda c, u: order(c, u, order_id, cancel=True))


@server.tool()
async def build_meal_combo(max_total: Cap, quantity_each: Quantity = 1,
                           max_eta_minutes: int | None = None, min_spice: int = 0) -> Combos:
    """Find two different compatible dishes from one open restaurant within the total cap."""
    def build(conn, owner):
        profile = current_profile(conn, owner)
        cap = min(max_total, profile["default_budget"]) if profile["default_budget"] is not None else max_total
        if profile.get("order_budget") is not None:
            cap = min(cap, profile["order_budget"])
        filters = Filters(max_price=int(cap)//quantity_each, max_eta_minutes=max_eta_minutes, min_spice=min_spice, limit=25)
        groups = catalogue(conn, profile, filters)["restaurants"]
        options = []
        for group in groups:
            dishes = catalogue(conn, profile, filters, group["id"])["dishes"]
            for a, b in combinations(dishes, 2):
                total = (a["price"] + b["price"]) * quantity_each
                if a["name"] != b["name"] and total <= cap:
                    options.append(dict(max_total=int(cap), restaurant_id=group["id"], dishes=[a,b], quantity_each=quantity_each,
                                        total=total, eta_minutes=max(a["eta_minutes"], b["eta_minutes"])))
                    break
            if len(options) == 3:
                break
        return {"combos": options}
    return await commerce(Combos, build)


@server.tool()
async def add_combo(first_dish_id: DishId, second_dish_id: DishId, quantity_each: Quantity, max_total: Cap) -> Basket:
    """Add both dishes in one database transaction."""
    def add(conn, owner):
        cart = Cart(conn, owner)
        cart.change("add", first_dish_id, quantity_each, cap=max_total)
        return cart.change("add", second_dish_id, quantity_each, cap=max_total)
    return await commerce(Basket, add)


@server.tool()
async def get_contextual_suggestions() -> Suggestions:
    """Suggest meals for local time, weather, preferences and remaining personal budget."""
    try:
        return await run_in_threadpool(suggestions, owner_context.get())
    except HTTPException as exc:
        code = exc.detail.get("code", "REJECTED") if isinstance(exc.detail, dict) else "REJECTED"
        raise ToolError(code) from None
    except SQLAlchemyError:
        raise ToolError("DATABASE_UNAVAILABLE") from None


@server.tool()
async def create_group_order(name: groups.Name, restaurant_id: groups.RestaurantId,
                             budget: Cap | None = None) -> groups.Group:
    """Create an empty shared cart. The host can issue an invitation from Group Orders."""
    data = groups.Create(name=name, restaurant_id=restaurant_id, budget=budget)
    return await commerce(groups.Group, lambda c, u: shared.create(c, u, data))


@server.tool()
async def view_group_cart(group_id: UUID) -> groups.Group:
    """Read your group's contributions, total and simulated delivery status."""
    return await commerce(groups.Group, lambda c, u: shared.SharedCart(c, u, group_id).view())


settings = Settings()
hosts = ["127.0.0.1:*", "localhost:*", "testserver", urlsplit(settings.mcp_public_url).netloc]
transport = server.streamable_http_app(stateless_http=True, json_response=True,
    transport_security=TransportSecuritySettings(allowed_hosts=hosts, allowed_origins=[settings.frontend_origin]))


async def authenticated_transport(scope, receive, send):
    if scope["type"] == "http":
        auth = dict(scope["headers"]).get(b"authorization", b"").decode("latin1")
        try:
            scheme, _, token = auth.partition(" ")
            if scheme.lower() != "bearer":
                raise HTTPException(401)
            owner = await run_in_threadpool(auth_api.active_user, token)
        except HTTPException as exc:
            return await JSONResponse({"detail": "Authentication required"}, status_code=exc.status_code,
                                      headers={"WWW-Authenticate": "Bearer"})(scope, receive, send)
        key = owner_context.set(owner)
        try:
            return await transport(scope, receive, send)
        finally:
            owner_context.reset(key)
    await transport(scope, receive, send)
