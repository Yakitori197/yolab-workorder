import json
import logging
import os
import time
from contextlib import contextmanager
from ipaddress import ip_address, ip_network
from secrets import compare_digest, token_urlsafe
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from . import jobs
from .body_limit import BodyLimit, configured_limit
from .factory import register
from .identity import (
    Access,
    Account,
    Change,
    Login,
    create_user,
    digest,
    dummy,
    hasher,
    production,
    scope,
    verify,
    weak,
)

EXPECTED_HEAD = "003"
prod = production()
COOKIE = "__Host-wo_session" if prod else "wo_session"
TRUSTED_PROXIES = tuple(
    ip_network(value.strip())
    for value in os.getenv("TRUSTED_PROXIES", "").split(",")
    if value.strip()
)


def client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    if not TRUSTED_PROXIES:
        return peer
    try:
        current = ip_address(peer)
        for raw in reversed(
            ",".join(request.headers.getlist("x-forwarded-for")).split(",")
        ):
            if not any(current in net for net in TRUSTED_PROXIES):
                break
            current = ip_address(raw.strip())
        return str(current)
    except ValueError:
        return peer


origin = (
    os.environ["WEB_ORIGIN"]
    if prod
    else os.getenv("WEB_ORIGIN", "http://127.0.0.1:5173")
)
if prod and not origin.startswith("https://"):
    raise RuntimeError("HTTPS required")
engine = create_engine(os.environ["DATABASE_URL"], hide_parameters=True)
app = FastAPI(title="YoLab Workorder")
management = FastAPI(openapi_url=None)
prefix = "/api/v1"
app.add_middleware(BodyLimit, prefix=prefix, limit=configured_limit())
requests = Counter("http_requests", "Responses", ["route", "status"])
latency = Histogram("http_latency_seconds", "Request time", ["route"])
logger = logging.getLogger("uvicorn.error")


@app.middleware("http")
async def observe(request: Request, call_next):
    start = time.monotonic()
    rid = str(uuid4())
    request.state.rid = rid
    response = await call_next(request)
    route = getattr(request.scope.get("route"), "path", "unknown")
    elapsed = time.monotonic() - start
    requests.labels(route, response.status_code).inc()
    latency.labels(route).observe(elapsed)
    response.headers.update(
        {
            "X-Request-ID": rid,
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        }
    )
    logger.info(
        json.dumps(
            {
                "request_id": rid,
                "route": route,
                "status": response.status_code,
                "ms": round(elapsed * 1000, 2),
            }
        )
    )
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, err: RequestValidationError):
    return JSONResponse({"detail": "invalid_input"}, 422)


@app.exception_handler(IntegrityError)
async def conflict(request: Request, err: IntegrityError):
    return JSONResponse({"detail": "conflict"}, 409)


@app.exception_handler(SQLAlchemyError)
async def unavailable(request: Request, err: SQLAlchemyError):
    return JSONResponse({"detail": "unavailable"}, 503)


@app.get("/live")
def live():
    return {"live": True}


@app.get("/ready")
def ready():
    with engine.connect() as c:
        if c.scalar(text("select version_num from alembic_version")) != EXPECTED_HEAD:
            raise HTTPException(503)
    return {"ready": True}


@management.get("/metrics")
def metrics(request: Request):
    key = os.getenv("METRICS_TOKEN")
    if not key:
        raise HTTPException(404)
    if not compare_digest(
        request.headers.get("authorization", "").encode(), f"Bearer {key}".encode()
    ):
        raise HTTPException(401)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def same_origin(request: Request):
    if request.headers.get("origin") != origin:
        raise HTTPException(403, "origin")


def serialize(c: Connection, tenant: object):
    scope(c, tenant)
    c.execute(
        text("select pg_advisory_xact_lock(hashtextextended(:t,0))"), {"t": str(tenant)}
    )


def profile(user, token: str):
    return {k: user[k] for k in ("id", "login", "role", "restricted")} | {
        "csrf": digest("csrf:" + token)
    }


@contextmanager
def authorized(request: Request, *, admin=False, limited=False, business=False):
    token = request.cookies.get(COOKIE, "")
    key = digest(token)
    with engine.begin() as c:
        tenant = c.scalar(text("select resolve_session(:k)"), {"k": key})
        if not tenant:
            raise HTTPException(401)
        if request.method == "GET" or business:
            scope(c, tenant)
        else:
            serialize(c, tenant)
        user = (
            c.execute(
                text("""select u.id,u.login,u.role,u.password_hash,u.tenant_id,s.restricted
        from sessions s join users u on (u.tenant_id,u.id)=(s.tenant_id,s.user_id)
        where s.tenant_id=:t and s.digest=:k and s.revoked_at is null and u.active
        and s.expires_at>clock_timestamp() and s.last_seen>clock_timestamp()-interval '30 minutes'"""),
                {"t": tenant, "k": key},
            )
            .mappings()
            .one_or_none()
        )
        if not user:
            raise HTTPException(401)
        if request.method != "GET":
            same_origin(request)
            if not compare_digest(
                request.headers.get("x-csrf-token", "").encode(),
                digest("csrf:" + token).encode(),
            ):
                raise HTTPException(403, "csrf")
        if (user.restricted and not limited) or (admin and user.role != "admin"):
            raise HTTPException(403)
        if not c.scalar(
            text("""update sessions set last_seen=clock_timestamp() where tenant_id=:t and digest=:k
        and revoked_at is null and expires_at>clock_timestamp() returning true"""),
            {"t": tenant, "k": key},
        ):
            raise HTTPException(401)
        c.execute(
            text(
                "select set_config('wo.actor',:a,true),set_config('wo.request',:r,true)"
            ),
            {"a": f"user:{user.id}", "r": request.state.rid},
        )
        yield c, user


def count_attempt(c: Connection, bucket: str):
    return c.scalar(
        text("""insert into login_limits as l values(:b,1,clock_timestamp())
        on conflict(bucket) do update set
        attempts=case when l.started<=now()-interval '15 minutes' then 1 else l.attempts+1 end,
        started=case when l.started<=now()-interval '15 minutes' then now() else l.started end
        returning attempts"""),
        {"b": bucket},
    )


def attempt(c: Connection, body: Login, ip: str):
    buckets = [
        (digest("ip:" + ip), 30),
        (digest(f"account:{body.company}:{body.login}"), 5),
    ]
    for bucket, limit in buckets:
        count = count_attempt(c, bucket)
        if count > limit:
            return 429
    tenant = c.scalar(text("select resolve_company(:slug)"), {"slug": body.company})
    if tenant:
        serialize(c, tenant)
    user = (
        c.execute(
            text("""select id,login,role,password_hash,must_change_password as restricted
        from users where tenant_id=:t and login=:login and active and
        (not must_change_password or (temporary_used_at is null and temporary_expires_at>clock_timestamp()))
        for update"""),
            {"t": tenant, "login": body.login},
        )
        .mappings()
        .one_or_none()
    )
    if not verify(user.password_hash if user else dummy, body.password) or not user:
        return 401
    for bucket, _ in buckets:
        c.execute(
            text("update login_limits set attempts=attempts-1 where bucket=:b"),
            {"b": bucket},
        )
    if user.restricted:
        c.execute(
            text(
                "update users set temporary_used_at=now() where tenant_id=:t and id=:id"
            ),
            {"t": tenant, "id": user.id},
        )
    token = token_urlsafe(32)
    c.execute(
        text("""insert into sessions(tenant_id,user_id,digest,restricted,expires_at)
    values(:t,:id,:key,:restricted,clock_timestamp()+case when :restricted then interval '5 minutes' else interval '12 hours' end)"""),
        {
            "t": tenant,
            "id": user.id,
            "key": digest(token),
            "restricted": user.restricted,
        },
    )
    return token, profile(user, token)


@app.post(prefix + "/login")
def login(request: Request, response: Response, body: Login):
    same_origin(request)
    with engine.begin() as c:
        result = attempt(c, body, client_ip(request))
    if isinstance(result, int):
        raise HTTPException(result, "login_failed")
    token, data = result
    response.set_cookie(COOKIE, token, httponly=True, samesite="lax", secure=prod)
    return data


@app.get(prefix + "/me")
def me(request: Request):
    with authorized(request, limited=True) as (_, user):
        return profile(user, request.cookies[COOKIE])


@app.post(prefix + "/logout")
def logout(request: Request, response: Response):
    with authorized(request, limited=True) as (c, user):
        c.execute(
            text(
                "update sessions set revoked_at=now() where tenant_id=:t and digest=:k"
            ),
            {"t": user.tenant_id, "k": digest(request.cookies[COOKIE])},
        )
    response.delete_cookie(COOKIE, secure=prod, httponly=True, samesite="lax")
    return {"ok": True}


def revoke(c: Connection, t: UUID, uid: UUID):
    c.execute(
        text(
            "update sessions set revoked_at=now() where tenant_id=:t and user_id=:id and revoked_at is null"
        ),
        {"t": t, "id": uid},
    )


@app.post(prefix + "/password")
def password(request: Request, body: Change):
    with authorized(request, limited=True) as (c, user):
        bucket = digest(f"pwchange:{user.tenant_id}:{user.id}")
        # Return errors normally here so the counter and revocation commit.
        if not user.restricted:
            if count_attempt(c, bucket) > 5:
                c.execute(
                    text(
                        "update sessions set revoked_at=now() where tenant_id=:t and digest=:k"
                    ),
                    {"t": user.tenant_id, "k": digest(request.cookies[COOKIE])},
                )
                return JSONResponse({"detail": "password_rate_limit"}, 429)
            if not verify(user.password_hash, body.current or ""):
                return JSONResponse({"detail": "wrong_password"}, 403)
        company = c.scalar(
            text("select slug from tenants where id=:t"), {"t": user.tenant_id}
        )
        if (
            len(body.password) < 12
            or weak(body.password, company, user.login)
            or verify(user.password_hash, body.password)
        ):
            raise HTTPException(422, "weak_password")
        c.execute(
            text("""update users set password_hash=:h,must_change_password=false,temporary_expires_at=null,
        temporary_used_at=null where tenant_id=:t and id=:id"""),
            {"h": hasher.hash(body.password), "t": user.tenant_id, "id": user.id},
        )
        c.execute(
            text("update login_limits set attempts=0 where bucket=:b"), {"b": bucket}
        )
        revoke(c, user.tenant_id, user.id)
    return {"ok": True}


@app.get(prefix + "/users")
def users(request: Request):
    with authorized(request, admin=True) as (c, user):
        return [
            dict(r)
            for r in c.execute(
                text(
                    "select id,login,role,active from users where tenant_id=:t order by login"
                ),
                {"t": user.tenant_id},
            ).mappings()
        ]


@app.post(prefix + "/users", status_code=201)
def add(request: Request, body: Account):
    with authorized(request, admin=True) as (c, user):
        return {"temporary": create_user(c, user.tenant_id, body)}


def target(c: Connection, t: UUID, uid: UUID):
    row = (
        c.execute(
            text(
                "select role,active from users where tenant_id=:t and id=:id for update"
            ),
            {"t": t, "id": uid},
        )
        .mappings()
        .one_or_none()
    )
    if not row:
        raise HTTPException(404)
    return row


@app.patch(prefix + "/users/{uid}")
def edit(request: Request, uid: UUID, body: Access):
    with authorized(request, admin=True) as (c, user):
        t = user.tenant_id
        old = target(c, t, uid)
        if (
            old.role == "admin"
            and old.active
            and (body.role != "admin" or not body.active)
            and not c.scalar(
                text(
                    "select exists(select from users where tenant_id=:t and id<>:id and role='admin' and active)"
                ),
                {"t": t, "id": uid},
            )
        ):
            raise HTTPException(409, "last_admin")
        c.execute(
            text(
                "update users set role=:role,active=:active where tenant_id=:t and id=:id"
            ),
            dict(t=t, id=uid, **body.model_dump()),
        )
        revoke(c, t, uid)
    return {"ok": True}


@app.post(prefix + "/users/{uid}/reset")
def reset(request: Request, uid: UUID):
    with authorized(request, admin=True) as (c, user):
        t = user.tenant_id
        target(c, t, uid)
        pw = token_urlsafe(24)
        c.execute(
            text("""update users set password_hash=:h,must_change_password=true,temporary_used_at=null,
        temporary_expires_at=now()+interval '15 minutes' where tenant_id=:t and id=:id"""),
            {"t": t, "id": uid, "h": hasher.hash(pw)},
        )
        revoke(c, t, uid)
    return {"temporary": pw}


register(app, authorized, engine)
jobs.register(app, authorized)
