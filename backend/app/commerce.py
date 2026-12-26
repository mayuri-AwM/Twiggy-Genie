import hashlib
import json
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text

from app.catalogue import DISH_ROWS, dietary_error, ordering_profile, reject, travel_minutes


class Cart:
    """One transaction per operation. Lock profile, cart, then preview in this order."""

    def __init__(self, conn, owner):
        self.conn = conn
        self.owner = owner
        self.base_profile = conn.execute(text("SELECT * FROM profiles WHERE user_id=:id FOR SHARE"),
                                    {"id": owner}).mappings().one()
        self.cart = conn.execute(text("SELECT * FROM carts WHERE user_id=:id FOR UPDATE"),
                                 {"id": owner}).mappings().one()
        self.profile = ordering_profile(self.base_profile, self.cart)

    def execute(self, sql, **values):
        return self.conn.execute(text(sql), {"cart": self.cart["id"], "owner": self.owner, **values})

    def snapshot(self, validate=True):
        rows = self.execute(DISH_ROWS.replace("SELECT d.*", "SELECT ci.quantity, d.*") + """
            JOIN cart_items ci ON ci.dish_id=d.id WHERE ci.cart_id=:cart
            ORDER BY d.id FOR SHARE OF d,r
        """).mappings()
        items, errors = [], []
        if self.profile.get("order_preferences_required") and not self.cart["preferences_set"]:
            errors.append("ORDER_PREFERENCES_REQUIRED")
        total = eta = 0
        restaurants = set()
        for row in rows:
            restaurants.add(row["restaurant_id"])
            if row["quantity"] > 999:
                errors.append("QUANTITY_LIMIT")
            issue = dietary_error(self.profile, row)
            if issue:
                errors.append(issue)
            if not row["is_open"]:
                errors.append("CLOSED_RESTAURANT")
            if row["city"] != self.profile["city"]:
                errors.append("OUTSIDE_DELIVERY_CITY")
            eta = max(eta, row["prep_minutes"] + travel_minutes(self.profile, row))
            total += row["quantity"] * row["price"]
            items.append({k: row[k] for k in ("id", "restaurant_id", "restaurant_name", "name", "quantity", "price", "allergens")})
        cap = self.cart["explicit_budget"]
        default = self.profile["default_budget"]
        if any(bound is not None and total > bound for bound in (cap, default)):
            errors.append("BUDGET_EXCEEDED")
        if validate and errors:
            reject(errors[0])
        return {"items": items, "total": total, "eta_minutes": eta, "warnings": sorted(set(errors)),
                "cart_id": str(self.cart["id"]), "version": self.cart["version"], "max_total": cap,
                "preferences_set": self.cart["preferences_set"], "order_diet": self.cart["order_diet"],
                "delivery_location": {k: self.profile.get(k) for k in ("city", "address", "lat", "lng")},
                "custom_delivery": bool(self.cart.get("delivery_city"))}

    def bump(self, cap):
        self.cart = self.execute("""
            UPDATE carts SET version=version+1, updated_at=now(), explicit_budget=:cap
            WHERE id=:cart RETURNING *
        """, cap=cap).mappings().one()
        self.execute("UPDATE order_previews SET expires_at=now() WHERE cart_id=:cart AND consumed_at IS NULL AND expires_at>now()")

    def preferences(self, diet, max_total):
        self.execute("""
            UPDATE carts SET preferences_set=true, order_diet=:diet, saved_budget=:budget WHERE id=:cart
        """, diet=diet, budget=max_total)
        self.bump(max_total)
        self.profile = ordering_profile(self.base_profile, self.cart)
        return self.snapshot(validate=False)

    def change(self, mode, dish_id, quantity=1, replacement=None, cap=None):
        if mode in ("add", "swap"):
            target = replacement or dish_id
            if not self.execute("SELECT 1 FROM dishes WHERE id=:id", id=target).scalar():
                reject("DISH_NOT_FOUND", 404)
        if mode == "add":
            self.execute("""
                INSERT INTO cart_items VALUES (:cart,:id,:qty)
                ON CONFLICT(cart_id,dish_id) DO UPDATE SET quantity=cart_items.quantity+excluded.quantity
            """, id=dish_id, qty=quantity)
        elif mode == "set":
            if not self.execute("UPDATE cart_items SET quantity=:qty WHERE cart_id=:cart AND dish_id=:id",
                                qty=quantity, id=dish_id).rowcount:
                reject("ITEM_NOT_IN_CART", 404)
        else:
            removed = self.execute("DELETE FROM cart_items WHERE cart_id=:cart AND dish_id=:id RETURNING quantity",
                                   id=dish_id).scalar()
            if removed is None:
                reject("ITEM_NOT_IN_CART", 404)
            if mode == "swap":
                self.execute("""
                    INSERT INTO cart_items VALUES (:cart,:id,:qty)
                    ON CONFLICT(cart_id,dish_id) DO UPDATE SET quantity=cart_items.quantity+excluded.quantity
                """, id=replacement, qty=removed)
        old_cap = self.cart["explicit_budget"]
        self.bump(old_cap if cap is None else min(cap, old_cap) if old_cap is not None else cap)
        return self.snapshot(validate=mode != "remove")

    def issue(self, snapshot, stage):
        identifier = uuid4()
        payload = json.dumps(snapshot, sort_keys=True)
        expiration = self.execute("""
            INSERT INTO order_previews(id,user_id,cart_id,cart_version,profile_version,total,snapshot,
                                       snapshot_hash,expires_at,confirmation_stage)
            VALUES (:id,:owner,:cart,:version,:profile,:total,CAST(:payload AS jsonb),:digest,
                    clock_timestamp()+interval '5 minutes',:stage) RETURNING expires_at
        """, id=identifier, version=self.cart["version"], profile=self.profile["version"],
            total=snapshot["total"], payload=payload, digest=hashlib.sha256(payload.encode()).hexdigest(),
            stage=stage).scalar_one()
        return {**snapshot, "confirmation_id": identifier, "expires_at": expiration,
                "confirmation_stage": stage}

    def preview(self, cap=None):
        if cap is not None:
            previous = self.cart["explicit_budget"]
            self.bump(min(previous, cap) if previous is not None else cap)
        current = self.snapshot()
        if not current["items"]:
            reject("EMPTY_CART")
        return self.issue(current, 1)

    def place(self, identifier):
        return self.confirm(identifier, self.snapshot, personal=True)

    def confirm(self, identifier, snapshot, *, personal=False):
        # Both checkout paths compare the complete, freshly validated snapshot.
        preview = self.execute("""
            SELECT * FROM order_previews WHERE id=:id AND cart_id=:cart AND user_id=:owner
            AND expires_at>clock_timestamp() AND consumed_at IS NULL FOR UPDATE
        """, id=identifier).mappings().one_or_none()
        if not preview:
            reject("INVALID_CONFIRMATION")
        current = snapshot()
        if preview["profile_version"] != self.profile["version"] or current != preview["snapshot"]:
            reject("PREVIEW_CHANGED")
        self.execute("UPDATE order_previews SET consumed_at=now() WHERE id=:id", id=identifier)
        if current["total"] > 2000 and preview["confirmation_stage"] == 1:
            return {"status": "CONFIRM_AGAIN", **self.issue(current, 2)}
        # A personal cart may contain several restaurants. Each restaurant gets
        # its own order and preview, all committed under the same confirmation.
        groups = {}
        for line in current["items"]:
            groups.setdefault(line["restaurant_id"], []).append(line)
        order_ids = []
        for index, (restaurant_id, lines) in enumerate(groups.items()):
            subtotal = sum(line["price"] * line["quantity"] for line in lines)
            if len(groups) == 1:
                eta = current["eta_minutes"]
            else:
                rows = self.execute(DISH_ROWS + """
                    JOIN cart_items ci ON ci.dish_id=d.id
                    WHERE ci.cart_id=:cart AND d.restaurant_id=:restaurant
                """, restaurant=restaurant_id).mappings()
                eta = max(row["prep_minutes"] + travel_minutes(self.profile, row) for row in rows)
            order_preview = identifier
            if index:
                part = {**current, "items": lines, "total": subtotal, "eta_minutes": eta}
                order_preview = self.issue(part, 2)["confirmation_id"]
                self.execute("UPDATE order_previews SET consumed_at=now() WHERE id=:id", id=order_preview)
            order_id = uuid4()
            self.execute("""
                INSERT INTO orders(id,user_id,restaurant_id,preview_id,total,status,created_at,ready_at,delivery_eta,
                                   delivery_city,delivery_address,delivery_lat,delivery_lng)
                VALUES (:id,:owner,:restaurant,:preview,:total,'PLACED',statement_timestamp(),statement_timestamp()+interval '30 seconds',
                        statement_timestamp()+:eta * interval '1 minute',:city,:address,:lat,:lng)
            """, id=order_id, restaurant=restaurant_id, preview=order_preview,
                total=subtotal, eta=eta, city=self.profile.get("city"),
                address=self.profile.get("address"), lat=self.profile.get("lat"), lng=self.profile.get("lng"))
            for line in lines:
                self.execute("""
                    INSERT INTO order_items(order_id,dish_id,dish_name,quantity,unit_price,allergens)
                    VALUES (:id,:dish,:name,:qty,:price,CAST(:allergens AS jsonb))
                """, id=order_id, dish=line["id"], name=line["name"], qty=line["quantity"],
                    price=line["price"], allergens=json.dumps(line["allergens"]))
            order_ids.append(order_id)
        if personal:
            self.execute("DELETE FROM cart_items WHERE cart_id=:cart")
            self.execute("""UPDATE carts SET delivery_city=NULL, delivery_address=NULL,
                            delivery_lat=NULL, delivery_lng=NULL WHERE id=:cart""")
            # Keep the saved choices and discard any tighter one-off cart limit.
            self.bump(self.cart["saved_budget"] if self.cart["preferences_set"] else None)
        return {"order_id": order_ids[0], "order_ids": order_ids, "status": "PLACED", "total": current["total"]}


STAGES = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED")


def order_view(row):
    elapsed = (row["as_of"] - row["created_at"]).total_seconds()
    index = min(4, max(0, int(elapsed // 15)))
    cancelled = row["cancelled_at"]
    if cancelled:
        index = min(4, max(0, int((cancelled-row["created_at"]).total_seconds() // 15)))
    timeline = [{"status": stage, "at": row["created_at"] + timedelta(seconds=i * 15)}
                for i, stage in enumerate(STAGES[:index + 1])]
    if cancelled:
        timeline.append({"status": "CANCELLED", "at": cancelled})
    return {"order_id": row["id"], "restaurant_id": row["restaurant_id"], "total": row["total"],
            "delivery_eta": row["delivery_eta"], "status": timeline[-1]["status"], "timeline": timeline,
            "delivery_address": row.get("delivery_address"), "delivery_city": row.get("delivery_city")}


def order(conn, owner, identifier, cancel=False):
    row = conn.execute(text("SELECT *,clock_timestamp() AS as_of FROM orders WHERE id=:id AND user_id=:owner FOR UPDATE"),
                       {"id": identifier, "owner": owner}).mappings().one_or_none()
    if not row:
        reject("ORDER_NOT_FOUND", 404)
    view = order_view(row)
    if cancel and view["status"] != "CANCELLED":
        if view["status"] in STAGES[3:]:
            reject("CANCELLATION_WINDOW_CLOSED")
        updated = conn.execute(text("UPDATE orders SET status='CANCELLED',cancelled_at=:stamp WHERE id=:id RETURNING *,clock_timestamp() AS as_of"),
                               {"id": identifier, "stamp": row["as_of"]}).mappings().one()
        view = order_view(updated)
    view["items"] = conn.execute(text("SELECT dish_id,dish_name,quantity,unit_price,allergens FROM order_items WHERE order_id=:id ORDER BY dish_id"),
                                 {"id": identifier}).mappings().all()
    return view
