from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import Field
from sqlalchemy import text

from app import auth_api
from app.catalogue import Filters, catalogue, ordering_profile, reject
from app.commerce import Cart, order, order_view
from app.profile_types import DeliveryLocation, Diet, Input
from app.coverage import validate_location

router = APIRouter(prefix="/api")
Owner = Annotated[UUID, Depends(auth_api.current_user)]
Quantity = Annotated[int, Field(strict=True, ge=1, le=999)]
DishId = Annotated[str, Field(pattern=r"^D[0-9]{4}$")]
Cap = Annotated[int, Field(strict=True, ge=0, le=2147483647)]


class CapRequest(Input):
    max_total: Cap | None = None


class OrderPreferences(Input):
    diet: Diet
    max_total: Cap | None


class Add(CapRequest):
    dish_id: DishId
    quantity: Quantity = 1


class Edit(Input):
    quantity: Quantity


class Swap(Input):
    replacement_dish_id: DishId


class Confirmation(Input):
    confirmation_id: UUID


def transaction(owner: Owner):
    with auth_api.engine().begin() as conn:
        yield conn


Connection = Annotated[object, Depends(transaction, scope="function")]


def current_profile(conn, owner):
    row = conn.execute(text("SELECT * FROM profiles WHERE user_id=:owner"), {"owner": owner}).mappings().one_or_none()
    if not row:
        reject("PROFILE_NOT_FOUND", 404)
    cart = conn.execute(text("SELECT * FROM carts WHERE user_id=:owner"), {"owner": owner}).mappings().one()
    return ordering_profile(row, cart)


@router.get("/restaurants")
def search(conn: Connection, owner: Owner, filters: Annotated[Filters, Query()]):
    return catalogue(conn, current_profile(conn, owner), filters)


@router.get("/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str, conn: Connection, owner: Owner, filters: Annotated[Filters, Query()]):
    return catalogue(conn, current_profile(conn, owner), filters, restaurant_id)


@router.get("/cart")
def view_cart(conn: Connection, owner: Owner):
    return Cart(conn, owner).snapshot(validate=False)


@router.patch("/cart/delivery-location")
def set_delivery(data: DeliveryLocation, conn: Connection, owner: Owner):
    validate_location(data.city, data.lat, data.lng)
    cart = Cart(conn, owner)
    if data.city != cart.profile["city"] and cart.snapshot(False)["items"]:
        reject("CLEAR_CART_BEFORE_CHANGING_CITY")
    cart.execute("""UPDATE carts SET delivery_city=:city,delivery_address=:address,
                    delivery_lat=:lat,delivery_lng=:lng WHERE id=:cart""", **data.model_dump())
    cart.bump(cart.cart["explicit_budget"])
    return Cart(conn, owner).snapshot(False)


@router.delete("/cart/delivery-location")
def clear_delivery(conn: Connection, owner: Owner):
    cart = Cart(conn, owner)
    if cart.profile["city"] != cart.base_profile["city"] and cart.snapshot(False)["items"]:
        reject("CLEAR_CART_BEFORE_CHANGING_CITY")
    cart.execute("""UPDATE carts SET delivery_city=NULL,delivery_address=NULL,
                    delivery_lat=NULL,delivery_lng=NULL WHERE id=:cart""")
    cart.bump(cart.cart["explicit_budget"])
    return Cart(conn, owner).snapshot(False)


@router.post("/cart/items")
def add_item(data: Add, conn: Connection, owner: Owner):
    return Cart(conn, owner).change("add", data.dish_id, data.quantity, cap=data.max_total)


@router.patch("/cart/items/{dish_id}")
def edit_item(dish_id: DishId, data: Edit, conn: Connection, owner: Owner):
    return Cart(conn, owner).change("set", dish_id, data.quantity)


@router.post("/cart/items/{dish_id}/swap")
def swap_item(dish_id: DishId, data: Swap, conn: Connection, owner: Owner):
    return Cart(conn, owner).change("swap", dish_id, replacement=data.replacement_dish_id)


@router.delete("/cart/items/{dish_id}")
def remove_item(dish_id: DishId, conn: Connection, owner: Owner):
    return Cart(conn, owner).change("remove", dish_id)


@router.patch("/cart/preferences")
def set_order_preferences(data: OrderPreferences, conn: Connection, owner: Owner):
    return Cart(conn, owner).preferences(data.diet, data.max_total)


@router.patch("/cart/budget")
def revise_cart_budget(data: CapRequest, conn: Connection, owner: Owner):
    if "max_total" not in data.model_fields_set:
        reject("EXPLICIT_BUDGET_REQUIRED", 422)
    cart = Cart(conn, owner)
    if cart.cart["preferences_set"]:
        cart.execute("UPDATE carts SET saved_budget=:budget WHERE id=:cart", budget=data.max_total)
    cart.bump(data.max_total)
    return cart.snapshot()


@router.post("/orders/preview")
def preview_order(conn: Connection, owner: Owner, data: CapRequest | None = None):
    return Cart(conn, owner).preview(data.max_total if data else None)


@router.post("/orders")
def place_order(data: Confirmation, conn: Connection, owner: Owner):
    return Cart(conn, owner).place(data.confirmation_id)


@router.get("/orders")
def history(conn: Connection, owner: Owner, limit: Annotated[int, Query(ge=1, le=100)] = 25):
    rows = conn.execute(text("""
        SELECT *,clock_timestamp() AS as_of FROM orders WHERE user_id=:owner
        ORDER BY created_at DESC,id DESC LIMIT :limit
    """), {"owner": owner, "limit": limit}).mappings()
    return {"orders": [order_view(row) for row in rows]}


@router.get("/orders/{order_id}")
def track(order_id: UUID, conn: Connection, owner: Owner):
    return order(conn, owner, order_id)


@router.post("/orders/{order_id}/cancel")
def cancel(order_id: UUID, conn: Connection, owner: Owner):
    return order(conn, owner, order_id, cancel=True)
