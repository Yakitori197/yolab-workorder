"""Tenant-scoped shop floor commands. All changes run within the caller's transaction."""

import json
import os
from datetime import UTC, date, datetime, timedelta
from secrets import compare_digest, token_hex, token_urlsafe
from typing import Annotated, Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import AwareDatetime, Field, StringConstraints
from sqlalchemy import Connection, Engine, text

from .identity import Form, digest, scope

Manager = ("admin", "supervisor")
Quality = ("admin", "inspector")
Kind = Literal["products", "stations", "customers"]
Code = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[\w./-]+$"
    ),
]
Label = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)
]
Positive = Annotated[int, Field(strict=True, gt=0, le=2147483647)]
kinds = {"products": "product_id", "stations": "station_id", "customers": "customer_id"}
bearer = HTTPBearer(auto_error=False)
tolerance = int(os.getenv("AOI_MAX_FUTURE_SECONDS", "120"))
if tolerance < 0:
    raise ValueError("Negative clock tolerance")


class Master(Form):
    code: Code
    name: Label
    active: bool = True


class Details(Form):
    product_id: UUID
    station_id: UUID
    customer_id: UUID
    quantity: Positive
    due_at: AwareDatetime


class Order(Details):
    order_no: Code


class Edit(Details):
    version: Positive


class Command(Form):
    action: Literal["assign", "start", "submit", "complete", "return", "cancel"]
    version: Positive
    assignee_id: UUID | None = None
    reason: Label | None = None


class Reading(Form):
    order_no: Code
    round: Positive
    event_id: Code
    result: Literal["OK", "NG"]
    defect_code: Code | None = None


class MachineReading(Reading):
    inspected_at: AwareDatetime


def rows(c: Connection, sql: str, **params):
    return [dict(r) for r in c.execute(text(sql), params).mappings()]


def one(c: Connection, sql: str, **params):
    row = c.execute(text(sql), params).mappings().one_or_none()
    if not row:
        raise HTTPException(404, "not_found")
    return dict(row)


def allow(u, roles):
    if u.role not in roles:
        raise HTTPException(403)


def require(condition, code=409):
    if not condition:
        raise HTTPException(code, "invalid_input" if code == 422 else "conflict")


def visible(u):
    if u.role in Manager:
        return "true"
    if u.role == "operator":
        return "o.assignee_id=:uid"
    return """(o.status='waiting' or exists(select from inspections i
        where i.tenant_id=:t and i.order_id=o.id and i.user_id=:uid))"""


def listing(c, u, page, status, station, start, end, q):
    require(1 <= page <= 1000000 and (not start or not end or start <= end), 422)
    params = {
        "t": u.tenant_id,
        "uid": u.id,
        "offset": (page - 1) * 25,
        "status": status,
        "station": station,
        "start": start,
        "end": end,
        "q": q.strip().lower(),
    }

    orders = rows(
        c,
        f"""select o.*,a.login as assignee,
        (select count(*) from inspections x where x.tenant_id=:t and x.order_id=o.id) as samples,
        (select count(*) from inspections x where x.tenant_id=:t and x.order_id=o.id and result='OK') as passed
        from work_orders o left join users a on a.tenant_id=:t and a.id=o.assignee_id
        join tenants tenant on tenant.id=:t
        join products p on p.tenant_id=:t and p.id=o.product_id
        join stations s on s.tenant_id=:t and s.id=o.station_id
        where o.tenant_id=:t and {visible(u)}
        and (:status='' or o.status=:status)
        and (cast(:station as uuid) is null or o.station_id=cast(:station as uuid))
        and (cast(:start as date) is null or o.due_at>=cast(:start as date)::timestamp at time zone tenant.timezone)
        and (cast(:end as date) is null or o.due_at<(cast(:end as date)+1)::timestamp at time zone tenant.timezone)
        and strpos(lower(o.order_no||' '||p.code||' '||s.code),:q)>0
        order by o.created_at desc,o.id limit 26 offset :offset""",
        **params,
    )
    data = {
        "orders": orders[:25],
        "operators": [],
        "page": page,
        "more": len(orders) > 25,
        "today": c.scalar(
            text("select (now() at time zone timezone)::date from tenants where id=:t"),
            params,
        ),
    }
    if u.role in Manager:
        data["operators"] = rows(
            c,
            "select id,login from users where tenant_id=:t and active and role='operator' order by login",
            **params,
        )
    for table, column in kinds.items():
        condition = (
            "true"
            if u.role in Manager
            else f"""exists(select from work_orders o where o.tenant_id=:t and o.{column}=m.id and {visible(u)})"""
        )
        data[table] = rows(
            c,
            f"select id,code,name,active from {table} m where m.tenant_id=:t and {condition} order by code",
            **params,
        )
    return data


def refs(c, t, body: Details):
    for table, column in kinds.items():
        one(
            c,
            f"select id from {table} where tenant_id=:t and id=:id and active for share",
            t=t,
            id=getattr(body, column),
        )


def locked(c, u, oid, version):
    old = one(
        c,
        f"select o.* from work_orders o where tenant_id=:t and id=:id and {visible(u)} for update",
        t=u.tenant_id,
        id=oid,
        uid=u.id,
    )
    require(old["version"] == version)
    return old


def event(c, u, new, action, old=None, reason=None):
    old = old or {}
    c.execute(
        text("""insert into order_events(tenant_id,order_id,seq,action,old_status,status,old_assignee,assignee_id,round,actor_id,reason)
        values(:tenant_id,:id,:version,:action,:old_status,:status,:prior,:assignee_id,:round,:actor,:reason)"""),
        {
            **new,
            "action": action,
            "old_status": old.get("status"),
            "prior": old.get("assignee_id"),
            "actor": u.id,
            "reason": reason,
        },
    )
    return new


def advance(c, u, oid, cmd: Command):
    a = cmd.action
    allow(
        u,
        Quality
        if a in ("complete", "return")
        else (*Manager, "operator")
        if a in ("start", "submit")
        else Manager,
    )
    old = locked(c, u, oid, cmd.version)
    state = old["status"]
    transitions = {
        "assign": ("pending", "returned"),
        "start": ("pending", "returned"),
        "submit": ("running",),
        "cancel": ("pending", "returned"),
        "return": ("waiting",),
        "complete": ("waiting",),
    }
    require(state in transitions[a])
    require(
        (a == "assign") == bool(cmd.assignee_id)
        and (a in ("cancel", "return")) == bool(cmd.reason),
        422,
    )
    assignee = cmd.assignee_id or old["assignee_id"]
    if a in ("start", "assign"):
        require(assignee)
        one(
            c,
            "select id from users where tenant_id=:t and id=:id and role='operator' and active for share",
            t=u.tenant_id,
            id=assignee,
        )
    if a in ("return", "complete"):
        check = one(
            c,
            """select count(*) as total,bool_or(result='NG') as bad from inspections
        where tenant_id=:t and order_id=:id and round=:r""",
            t=u.tenant_id,
            id=oid,
            r=old["round"],
        )
        require(check["total"] and check["bad"] == (a == "return"))
    target = {
        "start": "running",
        "assign": state,
        "submit": "waiting",
        "return": "returned",
        "complete": "completed",
        "cancel": "cancelled",
    }[a]
    new = one(
        c,
        """update work_orders set version=version+1,status=:state,assignee_id=:worker,round=round+:inc,
    submitted_at=case when :state='waiting' then clock_timestamp() else submitted_at end,
    completed_at=case when :state='completed' then clock_timestamp() end
    where tenant_id=:t and id=:id returning *""",
        t=u.tenant_id,
        id=oid,
        state=target,
        worker=assignee,
        inc=int(a == "start" and state == "returned"),
    )
    return event(c, u, new, a, old, cmd.reason)


def clock_ok(when: datetime, now: datetime):
    return when <= now + timedelta(seconds=tolerance)


def record(c, t, body: Reading, uid=None, kid=None):
    source = "aoi" if kid else "manual"
    payload = body.model_dump(mode="json")
    if isinstance(body, MachineReading):
        payload["inspected_at"] = body.inspected_at.astimezone(UTC).isoformat()
    fingerprint = digest(json.dumps([str(uid), payload], sort_keys=True))
    params = {"t": t, "source": source, "event": body.event_id}
    c.execute(
        text("select pg_advisory_xact_lock(hashtextextended(:key,1))"),
        {"key": f"{t}:{source}:{body.event_id}"},
    )
    existing = rows(
        c,
        "select id,fingerprint from inspections where tenant_id=:t and source=:source and event_id=:event",
        **params,
    )
    if existing:
        require(existing[0]["fingerprint"] == fingerprint)
        return {"id": existing[0]["id"]}
    order = one(
        c,
        "select * from work_orders where tenant_id=:t and order_no=:no for update",
        t=t,
        no=body.order_no,
    )
    require(order["status"] == "waiting" and body.round == order["round"])
    require((body.result == "NG") == bool(body.defect_code), 422)
    now = c.scalar(text("select clock_timestamp()"))
    when = body.inspected_at if isinstance(body, MachineReading) else now
    require(when >= order["submitted_at"] and clock_ok(when, now), 422)
    return one(
        c,
        """insert into inspections(tenant_id,order_id,round,source,user_id,key_id,event_id,fingerprint,result,defect_code,inspected_at,received_at)
       values(:t,:oid,:r,:source,:uid,:kid,:event,:fp,:result,:defect,:at,:now) returning id""",
        **params,
        oid=order["id"],
        r=body.round,
        uid=uid,
        kid=kid,
        fp=fingerprint,
        result=body.result,
        defect=body.defect_code,
        at=when,
        now=now,
    )


def key_guard(c, t, shared=False):
    lock = "pg_advisory_xact_lock_shared" if shared else "pg_advisory_xact_lock"
    c.execute(text(f"select {lock}(hashtextextended(:t,2))"), {"t": str(t)})


def machine(c, token, rid):
    p = token.partition(".")[0]
    t = c.scalar(text("select resolve_aoi(:p)"), {"p": p})
    if not t:
        raise HTTPException(401)
    scope(c, t)
    key_guard(c, t, True)
    keys = rows(
        c,
        """select id,digest from api_keys where tenant_id=:t and prefix=:p and revoked_at is null
        and (slot='current' or valid_until>clock_timestamp())""",
        t=t,
        p=p,
    )
    if not keys or not compare_digest(keys[0]["digest"], digest(token)):
        raise HTTPException(401)
    kid = keys[0]["id"]
    c.execute(
        text("select set_config('wo.actor',:a,true),set_config('wo.request',:r,true)"),
        {"a": f"key:{kid}", "r": rid},
    )
    return t, kid


def register(app: FastAPI, authorized, engine: Engine):
    prefix = "/api/v1"

    @app.get(prefix + "/factory")
    def factory(
        request: Request,
        page: int = 1,
        status: str = "",
        station: UUID | None = None,
        start: date | None = None,
        end: date | None = None,
        q: str = "",
    ):
        with authorized(request, business=True) as (c, u):
            return listing(c, u, page, status, station, start, end, q)

    @app.put(prefix + "/masters/{kind}")
    def master(request: Request, kind: Kind, body: Master):
        with authorized(request, business=True) as (c, u):
            allow(u, Manager)
            return one(
                c,
                f"""insert into {kind}(tenant_id,code,name,active) values(:t,:code,:name,:active)
            on conflict(tenant_id,code) do update set name=excluded.name,active=excluded.active
            where {kind}.tenant_id=:t returning id,code,name,active""",
                t=u.tenant_id,
                **body.model_dump(),
            )

    @app.post(prefix + "/orders", status_code=201)
    def create_order(request: Request, body: Order):
        with authorized(request, business=True) as (c, u):
            allow(u, Manager)
            refs(c, u.tenant_id, body)
            new = one(
                c,
                """insert into work_orders(tenant_id,order_no,product_id,station_id,customer_id,quantity,due_at)
            values(:t,:order_no,:product_id,:station_id,:customer_id,:quantity,:due_at) returning *""",
                t=u.tenant_id,
                **body.model_dump(),
            )
            return event(c, u, new, "create")

    @app.get(prefix + "/orders/{oid}")
    def detail(request: Request, oid: UUID):
        with authorized(request, business=True) as (c, u):
            p = {"t": u.tenant_id, "id": oid, "uid": u.id}
            order = one(
                c,
                f"select * from work_orders o where tenant_id=:t and id=:id and {visible(u)} for share",
                **p,
            )
            events = rows(
                c,
                """select e.*,a.login as actor,b.login as assignee from order_events e
            join users a on a.tenant_id=:t and a.id=e.actor_id left join users b on b.tenant_id=:t and b.id=e.assignee_id
            where e.tenant_id=:t and order_id=:id order by seq""",
                **p,
            )
            inspections = rows(
                c,
                """select i.round,i.result,i.source,i.defect_code,i.inspected_at,a.login as actor
                from inspections i left join users a on a.tenant_id=:t and a.id=i.user_id
                where i.tenant_id=:t and order_id=:id order by received_at""",
                **p,
            )
            return {"order": order, "events": events, "inspections": inspections}

    @app.put(prefix + "/orders/{oid}")
    def edit_order(request: Request, oid: UUID, body: Edit):
        with authorized(request, business=True) as (c, u):
            allow(u, Manager)
            old = locked(c, u, oid, body.version)
            require(old["status"] == "pending")
            refs(c, u.tenant_id, body)
            new = one(
                c,
                """update work_orders set product_id=:product_id,station_id=:station_id,customer_id=:customer_id,
            quantity=:quantity,due_at=:due_at,version=version+1 where tenant_id=:t and id=:id returning *""",
                t=u.tenant_id,
                id=oid,
                **body.model_dump(),
            )
            return event(c, u, new, "edit", old)

    @app.post(prefix + "/orders/{oid}/actions")
    def act(request: Request, oid: UUID, body: Command):
        with authorized(request, business=True) as (c, u):
            return advance(c, u, oid, body)

    @app.post(prefix + "/inspections")
    def inspect(request: Request, body: Reading):
        with authorized(request, business=True) as (c, u):
            allow(u, Quality)
            return record(c, u.tenant_id, body, uid=u.id)

    @app.post(prefix + "/aoi/inspections")
    def upload(
        request: Request,
        body: MachineReading,
        auth: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
    ):
        if not auth:
            raise HTTPException(401)
        with engine.begin() as c:
            t, kid = machine(c, auth.credentials, request.state.rid)
            return record(c, t, body, kid=kid)

    @app.get(prefix + "/keys")
    def keys(request: Request):
        with authorized(request, admin=True) as (c, u):
            return rows(
                c,
                """select prefix,slot,created_at,valid_until from api_keys where tenant_id=:t and revoked_at is null
              and (slot='current' or valid_until>clock_timestamp()) order by slot""",
                t=u.tenant_id,
            )

    @app.post(prefix + "/keys/rotate")
    def rotate(request: Request):
        with authorized(request, admin=True, business=True) as (c, u):
            t = u.tenant_id
            key_guard(c, t)
            p = token_hex(10)
            token = p + "." + token_urlsafe(32)
            c.execute(
                text(
                    "update api_keys set revoked_at=clock_timestamp() where tenant_id=:t and slot='previous' and revoked_at is null"
                ),
                {"t": t},
            )
            c.execute(
                text(
                    "update api_keys set slot='previous',valid_until=clock_timestamp()+interval '10 minutes' where tenant_id=:t and slot='current' and revoked_at is null"
                ),
                {"t": t},
            )
            c.execute(
                text(
                    "insert into api_keys(tenant_id,prefix,digest,slot,created_by) values(:t,:p,:d,'current',:u)"
                ),
                {"t": t, "p": p, "d": digest(token), "u": u.id},
            )
            return {"token": token}

    @app.post(prefix + "/keys/revoke")
    def revoke_keys(request: Request):
        with authorized(request, admin=True, business=True) as (c, u):
            key_guard(c, u.tenant_id)
            c.execute(
                text(
                    "update api_keys set revoked_at=clock_timestamp() where tenant_id=:t and revoked_at is null"
                ),
                {"t": u.tenant_id},
            )
            return {"ok": True}

    @app.get(prefix + "/audit")
    def audit(request: Request, offset: int = 0):
        with authorized(request, admin=True) as (c, u):
            return rows(
                c,
                """select a.*,u.login as actor_login,subject.login as target_login
            from audit_log a
            left join users u on u.tenant_id=a.tenant_id and 'user:'||u.id::text=a.actor
            left join users subject on a.entity='users' and subject.tenant_id=a.tenant_id and subject.id=a.target
            where a.tenant_id=:t order by at desc,a.id limit 100 offset :offset""",
                t=u.tenant_id,
                offset=max(0, offset),
            )
