from uuid import UUID
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.commerce_api import Cap, DishId, Quantity
from app.profile_types import Input

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
RestaurantId = Annotated[str, Field(pattern=r"^R[0-9]{3}$")]


class Create(Input):
    name: Name
    restaurant_id: RestaurantId
    budget: Cap | None = None


class Join(Input):
    token: str = Field(min_length=32, max_length=128)


class Revision(Input):
    version: int = Field(ge=1, strict=True)


class Change(Revision):
    quantity: Quantity


class Add(Change):
    dish_id: DishId


class Member(BaseModel):
    label: str
    mine: bool
    subtotal: int


class Line(BaseModel):
    id: UUID
    dish_id: str
    name: str
    quantity: int
    price: int
    member: str
    mine: bool


class Summary(BaseModel):
    id: UUID
    name: str
    restaurant: str
    budget: int | None
    member_count: int
    status: str
    total: int


class Group(BaseModel):
    id: UUID
    name: str
    restaurant_id: str
    restaurant: str
    budget: int | None
    version: int
    host: bool
    status: str
    total: int
    members: list[Member]
    items: list[Line]
    order_id: UUID | None
