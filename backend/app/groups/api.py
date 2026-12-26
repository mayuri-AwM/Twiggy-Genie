import asyncio
import json
from uuid import UUID

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app import auth_api
from app.commerce_api import Connection, Owner, Confirmation
from . import models, service
from .service import SharedCart

router = APIRouter(prefix="/api/groups", tags=["Group orders"])


@router.post("", response_model=models.Group)
def create(data: models.Create, conn: Connection, owner: Owner):
    return service.create(conn, owner, data)


@router.get("", response_model=list[models.Summary])
def groups(conn: Connection, owner: Owner):
    return service.list_groups(conn, owner)


@router.post("/invitation")
def invitation(data: models.Join, conn: Connection, owner: Owner):
    row = service.invitation(conn, data.token)
    return {"name": row["name"], "restaurant": row["restaurant"]}


@router.post("/join", response_model=models.Group)
def join(data: models.Join, conn: Connection, owner: Owner):
    return service.join(conn, owner, data.token)


@router.get("/{gid}", response_model=models.Group)
def view(gid: UUID, conn: Connection, owner: Owner):
    return SharedCart(conn,owner,gid).view()


@router.get("/{gid}/menu")
def menu(gid: UUID, conn: Connection, owner: Owner):
    return SharedCart(conn, owner, gid).menu()


@router.post("/{gid}/invite")
def invite(gid: UUID, conn: Connection, owner: Owner):
    return SharedCart(conn,owner,gid,edit=True,host=True).invite()


@router.post("/{gid}/items", response_model=models.Group)
def add(gid: UUID, data: models.Add, conn: Connection, owner: Owner):
    return SharedCart(conn,owner,gid,edit=True,version=data.version).change(data.quantity,dish=data.dish_id)


@router.patch("/{gid}/items/{line}", response_model=models.Group)
def update(gid: UUID, line: UUID, data: models.Change, conn: Connection, owner: Owner):
    return SharedCart(conn,owner,gid,edit=True,version=data.version).change(data.quantity,line=line)


@router.delete("/{gid}/items/{line}", response_model=models.Group)
def remove(gid: UUID, line: UUID, conn: Connection, owner: Owner, version: int = Query(ge=1)):
    return SharedCart(conn,owner,gid,edit=True,version=version).change(0,line=line)


@router.post("/{gid}/preview")
def preview(gid: UUID, data: models.Revision, conn: Connection, owner: Owner):
    return SharedCart(conn,owner,gid,edit=True,host=True,version=data.version).checkout()


@router.post("/{gid}/checkout")
def checkout(gid: UUID, data: Confirmation, conn: Connection, owner: Owner):
    return SharedCart(conn,owner,gid,edit=True,host=True).checkout(data.confirmation_id)


@router.post("/{gid}/close")
def close(gid: UUID, conn: Connection, owner: Owner):
    group = SharedCart(conn,owner,gid,edit=True,host=True)
    group.sql("UPDATE group_orders SET closed=true, invite_hash=NULL, version=version+1 WHERE id=:gid")
    return SharedCart(conn,owner,gid).view()


@router.get("/{gid}/stream")
async def stream(gid: UUID, owner: Owner):
    def read(previous=None):
        with auth_api.engine().begin() as conn:
            cart = SharedCart(conn, owner, gid)
            if previous and previous["status"] == "OPEN" and cart.group["version"] == previous["version"]:
                return previous
            return cart.view()

    first = await run_in_threadpool(read)

    async def changes():
        current, previous = first, None
        # Bound each connection and let the browser refresh authentication.
        for tick in range(45):
            if current != previous:
                yield "data: " + json.dumps({"type":"group","group":current},default=str) + "\n\n"
                previous = current
            elif tick % 5 == 0:
                yield ": keepalive\n\n"
            if current["status"] in ("CLOSED","DELIVERED","CANCELLED"):
                return
            await asyncio.sleep(2)
            current = await run_in_threadpool(read, current)
    return StreamingResponse(changes(), media_type="text/event-stream", headers={"X-Accel-Buffering":"no"})
