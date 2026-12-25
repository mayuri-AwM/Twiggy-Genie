from app.catalogue import Filters, catalogue


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def mappings(self):
        return self._rows


class _FakeConn:
    def __init__(self, rows):
        self._rows = rows

    def execute(self, *_args, **_kwargs):
        return _Result(self._rows)


def _row(dish_id, name, restaurant_id="R101", restaurant_name="Pune Spice", cuisine="North Indian", price=140):
    return {
        "id": dish_id,
        "restaurant_id": restaurant_id,
        "name": name,
        "price": price,
        "veg_type": "nonveg",
        "jain_friendly": False,
        "spice_level": 3,
        "allergens": [],
        "rating": 4.4,
        "prep_minutes": 15,
        "restaurant_name": restaurant_name,
        "city": "Pune",
        "cuisine": cuisine,
        "restaurant_rating": 4.5,
        "is_open": True,
        "lat": 18.5204,
        "lng": 73.8567,
    }


def test_tokenized_multiword_search_matches_separated_words():
    conn = _FakeConn([
        _row("D1001", "Chicken Kathi Roll (Regular)", cuisine="Street Food"),
        _row("D1002", "Butter Chicken (Regular)", cuisine="North Indian"),
    ])
    profile = {"city": "Pune", "lat": 18.5204, "lng": 73.8567, "diet": "nonveg", "allergens": []}

    roll_res = catalogue(conn, profile, Filters(query="chicken roll"))
    assert len(roll_res["restaurants"]) == 1
    assert [d["id"] for d in roll_res["restaurants"][0]["matching_dishes"]] == ["D1001"]

    north_res = catalogue(conn, profile, Filters(query="north butter"))
    assert len(north_res["restaurants"]) == 1
    assert [d["id"] for d in north_res["restaurants"][0]["matching_dishes"]] == ["D1002"]

    miss_res = catalogue(conn, profile, Filters(query="chicken biryani"))
    assert miss_res["restaurants"] == []
