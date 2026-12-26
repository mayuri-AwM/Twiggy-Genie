import hashlib
import base64
import hmac
from collections import Counter
from uuid import uuid4

from sqlalchemy import text

from app.catalogue import DISH_ROWS, Filters, catalogue, dietary_error, dish_display_name, ordering_profile, reject, travel_minutes
from app.commerce import Cart, order_view
from app.security import signing_key


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create(conn, user, data):
    gid = uuid4()
    restaurant = conn.execute(text("""
        SELECT r.city,r.is_open,p.city AS delivery FROM restaurants r
        JOIN profiles p ON p.user_id=:user WHERE r.id=:rid FOR SHARE
    """), {"rid": data.restaurant_id, "user": user}).mappings().first()
    if not restaurant or not restaurant["is_open"] or restaurant["city"] != restaurant["delivery"]:
        reject("RESTAURANT_UNAVAILABLE")
    conn.execute(text("""
        INSERT INTO group_orders(id,host_id,name,restaurant_id,budget)
        VALUES (:id,:user,:name,:restaurant_id,:budget)
    """), {"id": gid, "user": user, **data.model_dump()})
    conn.execute(text("INSERT INTO group_members VALUES (:id,:user,1)"), {"id": gid, "user": user})
    return SharedCart(conn, user, gid).view()


def invitation(conn, token, *, lock=False):
    # Never include member details or delivery data in the pre-join preview.
    row = conn.execute(text("""
        SELECT g.id, g.name, r.name AS restaurant FROM group_orders g
        JOIN restaurants r ON r.id=g.restaurant_id
        WHERE g.invite_hash=:key AND g.invite_until>clock_timestamp()
        AND NOT g.closed AND g.order_id IS NULL
    """ + (" FOR UPDATE OF g" if lock else "")), {"key": digest(token)}).mappings().first()
    if not row:
        reject("INVALID_OR_EXPIRED_INVITE", 404)
    return row


def join(conn, user, token):
    group = invitation(conn, token, lock=True)["id"]
    params = {"id": group, "user": user}
    count = conn.scalar(text("SELECT count(*) FROM group_members WHERE group_id=:id"), params)
    if not conn.scalar(text("SELECT 1 FROM group_members WHERE group_id=:id AND user_id=:user"), params):
        if count >= 20:
            reject("GROUP_FULL")
        conn.execute(text("INSERT INTO group_members VALUES (:id,:user,:seat)"), {**params, "seat": count+1})
        conn.execute(text("UPDATE group_orders SET version=version+1 WHERE id=:id"), params)
    return SharedCart(conn, user, group).view()


def list_groups(conn, user):
    # A single statement keeps the overview independent of the number of past groups.
    rows = conn.execute(text("""
        SELECT g.id AS gid, g.name, g.closed, g.budget, r.name AS restaurant,
            (SELECT count(*) FROM group_members WHERE group_id=g.id) AS member_count,
            o.id, o.restaurant_id, o.created_at, o.cancelled_at, o.delivery_eta,
            clock_timestamp() AS as_of,
            coalesce(o.total, (SELECT sum(i.quantity*d.price) FROM group_items i
                     JOIN dishes d ON i.dish_id=d.id WHERE i.group_id=g.id), 0) AS total
        FROM group_members m JOIN group_orders g ON g.id=m.group_id
        JOIN restaurants r ON r.id=g.restaurant_id LEFT JOIN orders o ON o.id=g.order_id
        WHERE m.user_id=:u ORDER BY (NOT g.closed AND g.order_id IS NULL) DESC, g.created_at DESC
        LIMIT 30
    """), {"u": user}).mappings()
    result = []
    for row in rows:
        status = order_view(row)["status"] if row["id"] else "CLOSED" if row["closed"] else "OPEN"
        result.append(dict(row, id=row["gid"], status=status))
    return result


class SharedCart:
    def __init__(self, conn, user, gid, *, edit=False, host=False, version=None):
        self.conn, self.user, self.id = conn, user, gid
        self.group = self.sql("""
            SELECT g.*,r.name AS restaurant FROM group_orders g
            JOIN group_members m ON m.group_id=g.id AND m.user_id=:user
            JOIN restaurants r ON r.id=g.restaurant_id WHERE g.id=:gid
        """ + (" FOR UPDATE OF g" if edit else " FOR SHARE OF g")).mappings().first()
        if not self.group:
            reject("GROUP_NOT_FOUND", 404)
        self.host = self.group["host_id"] == user
        if host and not self.host:
            reject("HOST_ONLY", 403)
        if edit and (self.group["closed"] or self.group["order_id"]):
            reject("GROUP_CLOSED")
        if version is not None and self.group["version"] != version:
            reject("GROUP_CHANGED_REFRESH")

    def sql(self, statement, **values):
        return self.conn.execute(text(statement), {"gid": self.id, "user": self.user, **values})

    def invite(self):
        # The caller holds the group write lock. Recover the same link on any
        # worker without storing a shareable credential in the database.
        signature = hmac.digest(signing_key().encode(), b"twiggy/group-invite/v1/" + self.id.bytes, "sha256")
        token = base64.urlsafe_b64encode(signature).decode().rstrip("=")
        key = digest(token)
        expires = self.group["invite_until"]
        if self.group["invite_hash"] != key or not self.sql(
            "SELECT invite_until > clock_timestamp() FROM group_orders WHERE id=:gid"
        ).scalar():
            expires = self.sql("""
                UPDATE group_orders SET invite_hash=:key, invite_until=clock_timestamp()+interval '2 hours'
                WHERE id=:gid RETURNING invite_until
            """, key=key).scalar_one()
        return {"token": token, "expires_at": expires}

    def members(self, lock=False):
        rows = self.sql("""
            SELECT m.seat,p.*,c.preferences_set,c.order_diet,c.saved_budget AS explicit_budget
            FROM group_members m JOIN profiles p USING(user_id) JOIN carts c USING(user_id)
            WHERE m.group_id=:gid ORDER BY m.seat
        """ + (" FOR SHARE OF p,c" if lock else "")).mappings()
        return {r["user_id"]: ordering_profile(r, r) for r in rows}

    def lines(self, lock=False):
        return self.sql(DISH_ROWS.replace("SELECT d.*", "SELECT i.user_id,i.id AS line_id,i.quantity,d.*") + """
            JOIN group_items i ON i.dish_id=d.id WHERE i.group_id=:gid ORDER BY i.id
        """ + (" FOR SHARE OF d,r" if lock else "")).mappings().all()

    def menu(self):
        people = self.members()
        host = people[self.group["host_id"]]
        menu = catalogue(self.conn, people[self.user], Filters(limit=100), self.group["restaurant_id"])
        menu["dishes"] = [d for d in menu["dishes"] if not dietary_error(host, d)]
        return menu

    def view(self):
        g = self.group
        seats = self.sql("SELECT user_id,seat FROM group_members WHERE group_id=:gid ORDER BY seat")
        labels = {u: "Host" if seat == 1 else f"Guest {seat-1}" for u,seat in seats}
        status = "CLOSED" if g["closed"] else "OPEN"
        prices = {}
        if g["order_id"]:
            row = self.sql("SELECT *,clock_timestamp() AS as_of FROM orders WHERE id=:id",
                           id=g["order_id"]).mappings().one()
            status = order_view(row)["status"]
            prices = dict(self.sql("SELECT dish_id,unit_price FROM order_items WHERE order_id=:id",
                                   id=g["order_id"]).all())
        totals = Counter()
        items = []
        for d in self.lines():
            u = d["user_id"]
            price = prices.get(d["id"], d["price"])
            totals[u] += price * d["quantity"]
            items.append(dict(id=d["line_id"], dish_id=d["id"], name=dish_display_name(d["name"]),
                              quantity=d["quantity"], price=price, member=labels[u], mine=u==self.user))
        return {**{k: g[k] for k in ("id","name","restaurant_id","restaurant","version","budget","order_id")},
                "host": self.host, "status": status, "total": sum(totals.values()), "items": items,
                "members": [dict(label=label, mine=u==self.user, subtotal=totals[u]) for u,label in labels.items()]}

    def snapshot(self):
        people = self.members(lock=True)
        host = people[self.group["host_id"]]
        if host["order_preferences_required"] and not host["preferences_set"]:
            reject("ORDER_PREFERENCES_REQUIRED")
        totals, dishes, allocation = Counter(), {}, []
        eta = 0
        for d in self.lines(lock=True):
            p = people[d["user_id"]]
            if p["order_preferences_required"] and not p["preferences_set"]:
                reject("ORDER_PREFERENCES_REQUIRED")
            if d["restaurant_id"] != self.group["restaurant_id"]:
                reject("WRONG_RESTAURANT")
            if not d["is_open"] or d["city"] != host["city"]:
                reject("RESTAURANT_UNAVAILABLE")
            if dietary_error(p, d) or dietary_error(host, d):
                reject("MEMBER_DIET_OR_ALLERGEN_CONFLICT")
            totals[p["seat"]] += d["quantity"] * d["price"]
            cap = p.get("order_budget") if p["preferences_set"] else p["default_budget"]
            if cap is not None and totals[p["seat"]] > cap:
                reject("MEMBER_BUDGET_EXCEEDED")
            line = dishes.setdefault(d["id"], {**{k:d[k] for k in ("id","name","price","allergens","restaurant_id")},
                                               "quantity": 0})
            line["quantity"] += d["quantity"]
            if line["quantity"] > 999:
                reject("QUANTITY_LIMIT")
            eta = max(eta, d["prep_minutes"] + travel_minutes(host,d))
            allocation.append([p["seat"],p["version"],d["id"],d["quantity"]])
        total = sum(totals.values())
        if self.group["budget"] is not None and total > self.group["budget"]:
            reject("GROUP_BUDGET_EXCEEDED")
        return dict(group_id=str(self.id), version=self.group["version"], items=list(dishes.values()),
                    total=total, eta_minutes=eta, allocation=allocation)

    def change(self, quantity, *, line=None, dish=None):
        if dish:
            if not self.sql("SELECT 1 FROM dishes WHERE id=:id", id=dish).scalar():
                reject("DISH_NOT_FOUND",404)
            old = self.sql("SELECT quantity FROM group_items WHERE group_id=:gid AND user_id=:user AND dish_id=:dish",
                           dish=dish).scalar() or 0
            if old + quantity > 999:
                reject("QUANTITY_LIMIT")
            self.sql("""INSERT INTO group_items VALUES (:id,:gid,:user,:dish,:qty)
                ON CONFLICT(group_id,user_id,dish_id) DO UPDATE SET quantity=excluded.quantity""",
                id=uuid4(),dish=dish,qty=old+quantity)
        else:
            op = "DELETE FROM group_items" if quantity == 0 else "UPDATE group_items SET quantity=:qty"
            if not self.sql(op+" WHERE group_id=:gid AND user_id=:user AND id=:id", id=line,qty=quantity).rowcount:
                reject("ITEM_NOT_FOUND",404)
        if quantity:
            self.snapshot()
        self.sql("UPDATE group_orders SET version=version+1 WHERE id=:gid")
        return SharedCart(self.conn,self.user,self.id).view()

    def checkout(self, confirmation=None):
        cart = Cart(self.conn, self.user)
        # Group delivery uses the host's saved profile, independently of their personal cart.
        cart.profile = dict(cart.base_profile)
        if confirmation is None:
            snapshot = self.snapshot()
            if not snapshot["items"]:
                reject("EMPTY_CART")
            result = cart.issue(snapshot, 1)
        else:
            result = cart.confirm(confirmation, self.snapshot)
            if result.get("order_id"):
                self.sql("""UPDATE group_orders SET order_id=:id,invite_hash=NULL,version=version+1
                            WHERE id=:gid""", id=result["order_id"])
                return result
        return {k:v for k,v in result.items() if k != "allocation"}
