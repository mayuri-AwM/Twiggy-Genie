from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.suggestions import service
from app.auth_api import resolve_token

client = TestClient(app)


def user(budget=5000, allergens=None):
    result = client.post("/api/eval/token", json={"diet":"veg","allergens":allergens or [],
                                                 "city":"Bengaluru","budget":budget})
    assert result.status_code == 200 and set(result.json()) == {"token"}
    return {"Authorization": "Bearer " + result.json()["token"]}


def call(headers, method, path, data=None, status=200):
    res = client.request(method, "/api/groups"+path, headers=headers, json=data)
    assert res.status_code == status, res.text
    return res.json()


def test_group_checkout(isolated):
    owner, guest, stranger = user(), user(), user()
    g = call(owner,"POST","",{"name":"Lunch","restaurant_id":"R001","budget":2500})
    path = "/" + g["id"]
    call(stranger,"GET",path,status=404)
    assert call(stranger,"GET","") == []
    assert call(owner,"GET","")[0]["member_count"] == 1
    invite = call(owner, "POST", path+"/invite")
    assert call(owner, "POST", path+"/invite") == invite
    token = invite["token"]
    assert call(guest, "POST", "/invitation", {"token":token}) == {
        "name": "Lunch", "restaurant": g["restaurant"]
    }
    call(guest, "GET", path, status=404)
    g = call(guest,"POST","/join",{"token":token})
    assert call(guest, "POST", "/join", {"token":token}) == g
    call(guest, "POST", path+"/invite", status=403)
    add = {"version":g["version"],"dish_id":"D0001","quantity":5}
    g = call(guest,"POST",path+"/items",add)
    call(owner,"POST",path+"/items",add,409)
    line = path+"/items/"+g["items"][0]["id"]
    call(owner,"PATCH",line,{"version":g["version"],"quantity":2},404)
    call(guest,"POST",path+"/preview",{"version":g["version"]},403)
    preview = call(owner,"POST",path+"/preview",{"version":g["version"]})
    g = call(owner,"POST",path+"/items",{**add,"quantity":1,"version":g["version"]})
    assert g["total"] == 2058 and len(g["members"]) == 2
    def confirm(p, status=200):
        return call(owner,"POST",path+"/checkout",{"confirmation_id":p["confirmation_id"]},status)
    confirm(preview,409)
    preview = call(owner,"POST",path+"/preview",{"version":g["version"]})
    second = confirm(preview)
    assert second["status"] == "CONFIRM_AGAIN"
    confirm(preview,409)
    result = confirm(second)
    confirm(second,409)
    assert call(guest,"GET",path)["order_id"] == result["order_id"]
    summary = call(guest, "GET", "")[0]
    assert summary["total"] == 2058 and summary["status"] == "PLACED"
    assert client.get("/api/cart", headers=owner).json()["items"] == []
    order = client.get("/api/orders/"+result["order_id"],headers=owner).json()
    assert order["items"][0]["quantity"] == 6
    call(stranger,"POST","/join",{"token":token},404)


def test_group_safety(isolated):
    owner = user()
    path = "/" + call(owner,"POST","",{"name":"Dinner","restaurant_id":"R001","budget":400})["id"]
    key = call(owner,"POST",path+"/invite")["token"]
    guest = user(allergens=["peanut"])
    g = call(guest,"POST","/join",{"token":key})
    item = {"dish_id":"D0001","version":g["version"],"quantity":2}
    call(guest,"POST",path+"/items",item,409)
    call(guest,"POST",path+"/items",{**item,"quantity":1,"dish_id":"D0026"},409)
    g = call(guest,"POST",path+"/items",{**item,"quantity":1})
    isolated.execute(text("""UPDATE dishes SET allergens='["peanut"]' WHERE id='D0001'"""))
    call(owner,"POST",path+"/preview",{"version":g["version"]},409)
    call(guest,"DELETE",path+"/items/"+g["items"][0]["id"]+"?version="+str(g["version"]))
    call(guest,"POST",path+"/close",status=403)
    call(owner,"POST",path+"/close")
    call(guest,"POST","/join",{"token":key},404)


def test_suggestions(isolated,monkeypatch):
    h = user(350,["peanut"])
    monkeypatch.setattr("app.suggestions.api.weather",lambda city: None)
    result = client.get("/api/suggestions",headers=h).json()
    assert result["weather"] is None and result["suggestions"]
    owner = resolve_token(h["Authorization"].split()[1])
    morning = service.recommend(isolated,owner,service.Weather(temperature=20,condition="Rainy"),8)
    assert morning.time_period == "Morning"
    assert all(d.price <= 350 and "peanut" not in d.allergens and d.veg_type=="veg" for d in morning.suggestions)


def test_group_host_constraints_and_cart_isolation(isolated):
    host, guest = user(allergens=["peanut"]), user()
    path = "/" + call(host,"POST","",{"name":"Lunch","restaurant_id":"R001"})["id"]
    token = call(host, "POST", path+"/invite")["token"]
    group = call(guest, "POST", "/join", {"token":token})
    item = {"dish_id":"D0001", "version":group["version"], "quantity":1}
    isolated.execute(text("""UPDATE dishes SET allergens='["peanut"]' WHERE id='D0001'"""))
    assert "D0001" not in {d["id"] for d in call(guest,"GET",path+"/menu")["dishes"]}
    call(guest, "POST", path+"/items", item, 409)
    isolated.execute(text("""UPDATE dishes SET allergens='[]' WHERE id='D0001'"""))
    group = call(guest, "POST", path+"/items", item)
    assert client.post("/api/cart/items", headers=host, json={"dish_id":"D0001"}).status_code == 200
    individual = client.post("/api/orders/preview", headers=host).json()
    shared = call(host, "POST", path+"/preview", {"version":group["version"]})
    call(host, "POST", path+"/checkout", {"confirmation_id":individual["confirmation_id"]}, 409)
    assert client.post("/api/orders", headers=host,
                       json={"confirmation_id":shared["confirmation_id"]}).status_code == 409
    call(host, "POST", path+"/checkout", {"confirmation_id":shared["confirmation_id"]})
    assert client.get("/api/cart", headers=host).json()["total"] == 343


def test_weather_cache_and_outage(monkeypatch):
    calls = []
    def unavailable(url, **kwargs):
        calls.append(kwargs["params"])
        raise service.httpx.TimeoutException("offline")
    monkeypatch.setattr(service, "_cache", {})
    monkeypatch.setattr(service.httpx, "get", unavailable)
    assert service.weather("Pune") is None
    assert service.weather("Pune") is None
    assert len(calls) == 1
    assert (calls[0]["latitude"], calls[0]["longitude"]) == service.CENTERS["Pune"]


def test_one_invitation_per_group(isolated):
    host, guest = user(), user()
    def create(name):
        return "/" + call(host, "POST", "", {"name": name, "restaurant_id": "R001"})["id"]
    path, other = create("Dinner"), create("Lunch")
    link = call(host, "POST", path+"/invite")
    assert link["token"] != call(host, "POST", other+"/invite")["token"]
    isolated.execute(text("UPDATE group_orders SET invite_until=now()-interval '1 minute' WHERE id=:id"),
                     {"id": path[1:]})
    data = {"token": link["token"]}
    call(guest, "POST", "/invitation", data, 404)
    call(guest, "POST", "/join", data, 404)
    renewed = call(host, "POST", path+"/invite")
    assert renewed["token"] == link["token"] and renewed["expires_at"] > link["expires_at"]
    assert call(guest, "POST", "/join", data)["name"] == "Dinner"
    assert call(host, "POST", path+"/invite") == renewed
    call(host, "POST", path+"/close")
    call(host, "POST", path+"/invite", status=409)
    call(guest, "POST", "/invitation", data, 404)
