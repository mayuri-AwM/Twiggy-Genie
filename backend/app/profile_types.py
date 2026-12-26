from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
City = Literal["Pune", "Bengaluru", "Hyderabad", "Chennai", "Mumbai", "Delhi"]
Budget = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Address = Annotated[str, Field(min_length=1, max_length=500)]
Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]
Email = Annotated[str, Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")]
Allergens = Annotated[list[Annotated[str, Field(min_length=1, max_length=60)]], Field(max_length=30)]
CENTERS = {"Pune": (18.5204, 73.8567), "Bengaluru": (12.9716, 77.5946),
           "Hyderabad": (17.3850, 78.4867), "Chennai": (13.0827, 80.2707),
           "Delhi": (28.6139, 77.2090), "Mumbai": (19.0760, 72.8777)}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    @field_validator("allergens", check_fields=False)
    @classmethod
    def normalize_allergens(cls, values):
        if values is None:
            return None
        aliases = {"peanuts": "peanut", "tree_nuts": "tree_nut", "eggs": "egg"}
        items = [v.strip().lower().replace("-", "_").replace(" ", "_") for v in values]
        if "" in items:
            raise ValueError("Empty allergen")
        return sorted({aliases.get(v, v) for v in items})


class EvalProfile(Input):
    city: City
    diet: Diet
    allergens: Allergens
    budget: Budget


class Signup(Input):
    city: City
    allergens: Allergens = Field(default_factory=list)
    # Accept older clients that supplied these fields at signup.
    diet: Diet = "nonveg"
    budget: Budget | None = None
    email: Email
    password: Annotated[SecretStr, Field(min_length=12, max_length=128)]
    address: Address
    lat: Latitude
    lng: Longitude


class Login(Input):
    email: Email
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class ProfilePatch(Input):
    city: City | None = None
    address: Address | None = None
    lat: Latitude | None = None
    lng: Longitude | None = None
    diet: Diet | None = None
    allergens: Allergens | None = None
    budget: Budget | None = None

    @model_validator(mode="after")
    def validate_patch(self):
        fields = self.model_fields_set
        if not fields or any(getattr(self, k) is None for k in fields):
            raise ValueError("Supply at least one non-null field.")
        if ("lat" in fields) != ("lng" in fields):
            raise ValueError("Supply both coordinates.")
        if fields & {"address", "city"} and "lat" not in fields:
            raise ValueError("Supply coordinates for the new location.")
        return self


class Profile(Input):
    city: City
    diet: Diet
    allergens: Allergens
    budget: Budget | None
    address: str | None
    lat: Latitude
    lng: Longitude


class Token(BaseModel):
    token: str

class DeliveryLocation(Input):
    city: City
    address: Address
    lat: Latitude
    lng: Longitude


class SocialProfile(DeliveryLocation):
    allergens: Allergens = Field(default_factory=list)
