from uuid import uuid4

from app.commerce import Cart


class Result:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return self

    def __iter__(self):
        return iter(self.rows)

    def one_or_none(self):
        return self.rows[0] if self.rows else None


class TestCart(Cart):
    __test__ = False

    def __init__(self, snapshot):
        self.cart = {"id": uuid4(), "preferences_set": True, "saved_budget": 5000}
        self.profile = {"version": 1, "lat": 12.97, "lng": 77.59}
        self.current = snapshot
        self.writes = []
        self.issued = []

    def snapshot(self):
        return self.current

    def issue(self, snapshot, stage):
        self.issued.append((snapshot, stage))
        return {"confirmation_id": uuid4()}

    def execute(self, sql, **values):
        self.writes.append((sql, values))
        if "SELECT * FROM order_previews" in sql:
            return Result([{"profile_version": 1, "snapshot": self.current, "confirmation_stage": 1}])
        if "SELECT d.*" in sql:
            return Result([{"prep_minutes": 15, "lat": 12.97, "lng": 77.59}])
        return Result([])

    def bump(self, cap):
        pass


def test_mixed_cart_creates_one_order_per_restaurant():
    lines = [{"id": "D0001", "restaurant_id": "R001", "name": "Dosa", "price": 100,
              "quantity": 2, "allergens": []},
             {"id": "D0151", "restaurant_id": "R007", "name": "Rice", "price": 150,
              "quantity": 1, "allergens": []}]
    cart = TestCart({"items": lines, "total": 350, "eta_minutes": 15})
    result = cart.confirm(uuid4(), cart.snapshot, personal=True)
    assert len(result["order_ids"]) == 2
    assert result["total"] == 350
    orders = [values for sql, values in cart.writes if "INSERT INTO orders(" in sql]
    assert [(o["restaurant"], o["total"]) for o in orders] == [("R001", 200), ("R007", 150)]
    assert cart.issued[0][0]["items"] == [lines[1]]
    assert cart.issued[0][1] == 2
