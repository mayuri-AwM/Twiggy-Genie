from datetime import datetime
from uuid import UUID
from pydantic import BaseModel


class Dish(BaseModel):
    id: str
    restaurant_id: str
    name: str
    price: int
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    rating: float
    prep_minutes: int
    eta_minutes: int


class Restaurant(BaseModel):
    id: str
    name: str
    cuisine: str
    rating: float
    is_open: bool
    eta_minutes: int
    matching_dishes: list[Dish]


class Results(BaseModel):
    restaurants: list[Restaurant]


class Menu(BaseModel):
    restaurant_id: str
    restaurant_name: str = ""
    dishes: list[Dish]


class Line(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str | None = None
    name: str
    price: int
    quantity: int
    allergens: list[str]


class Basket(BaseModel):
    cart_id: UUID
    version: int
    items: list[Line]
    total: int
    eta_minutes: int
    warnings: list[str]
    max_total: int | None
    preferences_set: bool = False
    order_diet: str | None = None


class Preview(Basket):
    confirmation_id: UUID
    expires_at: datetime
    confirmation_stage: int


class Placement(BaseModel):
    status: str
    total: int
    order_id: UUID | None = None
    order_ids: list[UUID] | None = None
    confirmation_id: UUID | None = None
    expires_at: datetime | None = None
    items: list[Line] | None = None
    eta_minutes: int | None = None


class Event(BaseModel):
    status: str
    at: datetime


class Purchased(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: int
    allergens: list[str]


class Order(BaseModel):
    order_id: UUID
    restaurant_id: str
    total: int
    delivery_eta: datetime
    status: str
    timeline: list[Event]
    items: list[Purchased]


class Combo(BaseModel):
    max_total: int
    restaurant_id: str
    dishes: list[Dish]
    quantity_each: int
    total: int
    eta_minutes: int


class Combos(BaseModel):
    combos: list[Combo]
