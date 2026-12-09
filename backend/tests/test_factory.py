import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from test_identity import admin, base, browser, clean, login, owner, pw

from yolab_workorder import api, factory
from yolab_workorder.identity import hasher, scope

__all__ = ["clean"]


def send(b, path, data=None, verb="post", expect=200):
    r = b.request(verb, base + path, json=data)
    assert r.status_code == expect, (path, r.status_code, r.text[:120])
    return r.json()


def get(b, path, expect=200):
    return send(b, path, verb="get", expect=expect)


def masters(b, code="AB"):
    return {
        key: send(
            b, "/masters/" + kind, {"code": code, "name": "Sample " + kind}, "put"
        )["id"]
        for kind, key in factory.kinds.items()
    }


def action(b, o, a, expect=200, **kwargs):
    return send(
        b,
        "/orders/" + o["id"] + "/actions",
        {"action": a, "version": o["version"], **kwargs},
        expect=expect,
    )


def create(b, refs, no="WO-1"):
    return send(
        b,
        "/orders",
        {**refs, "quantity": 42, "order_no": no, "due_at": "2027-01-01T00:00:00Z"},
        expect=201,
    )


def prepare(b, refs, worker):
    o = create(b, refs)
    o = action(b, o, "assign", assignee_id=worker)
    return action(b, action(b, o, "start"), "submit")


def sample(o, result="OK"):
    data = {
        "order_no": o["order_no"],
        "round": o["round"],
        "event_id": uuid4().hex,
        "result": result,
    }
    if result == "NG":
        data["defect_code"] = "scratch"
    return data


def stamp(data, order, offset=timedelta(0)):
    submitted = datetime.fromisoformat(order["submitted_at"])
    return {**data, "inspected_at": (submitted + offset).isoformat()}


def aoi(token, body, expect=200):
    b = browser()
    b.headers["authorization"] = "Bearer " + token
    return send(b, "/aoi/inspections", body, expect=expect)


@pytest.fixture
def shop(clean):
    with owner.begin() as c:
        h = hasher.hash(pw)
        ids = {}
        for name, role in (
            ("lead", "supervisor"),
            ("jim", "operator"),
            ("sam", "operator"),
            ("qc", "inspector"),
            ("qa", "inspector"),
        ):
            ids[name] = str(
                c.scalar(
                    text(
                        "insert into users(tenant_id,login,role,password_hash,must_change_password) values(:t,:n,:r,:h,false) returning id"
                    ),
                    {"t": clean, "n": name, "r": role, "h": h},
                )
            )
    b = admin()
    return b, masters(b), ids


def person(name):
    b = browser()
    assert login(b, name=name).status_code == 200
    return b


def test_flow(shop):
    b, refs, ids = shop
    lead = person("lead")
    worker = person("jim")
    other = person("sam")
    qc = person("qc")
    qa = person("qa")
    o = create(lead, refs)
    path = "/orders/" + o["id"]
    assert not get(worker, "/factory")["products"]
    get(qc, path, 404)
    edit = {**refs, "quantity": 12, "due_at": o["due_at"], "version": 1}
    o = send(lead, path, edit, "put")
    assert o["quantity"] == 12
    action(lead, o, "start", 409)
    action(lead, o, "assign", 422)
    action(lead, o, "assign", 404, assignee_id=ids["qc"])
    action(qc, o, "assign", 403, assignee_id=ids["jim"])
    assigned = action(lead, o, "assign", assignee_id=ids["jim"])
    action(lead, o, "assign", 409, assignee_id=ids["sam"])
    action(other, assigned, "start", 404)
    assert get(worker, "/factory")["orders"][0]["assignee"] == "jim"
    assert not get(other, "/factory")["orders"]
    running = action(worker, assigned, "start")
    send(lead, path, {**edit, "version": running["version"]}, "put", 409)
    action(lead, running, "cancel", 409, reason="closed")
    send(b, "/inspections", sample(running), expect=409)
    waiting = action(worker, running, "submit")
    assert get(qc, "/factory")["orders"][0]["id"] == o["id"]
    action(worker, waiting, "complete", 403)
    action(qc, waiting, "complete", 409)
    send(lead, "/inspections", sample(waiting), expect=403)
    send(qc, "/inspections", {**sample(waiting), "defect_code": "x"}, expect=422)
    send(qc, "/inspections", {**sample(waiting), "result": "NG"}, expect=422)
    ok = sample(waiting)
    assert send(qc, "/inspections", ok) == send(qc, "/inspections", ok)
    action(qc, waiting, "return", 409, reason="unnecessary")
    send(qc, "/inspections", sample(waiting, "NG"))
    action(qc, waiting, "complete", 409)
    action(qc, waiting, "return", 422)
    back = action(qc, waiting, "return", reason="polish")
    again = action(worker, back, "start")
    assert again["round"] == 2
    second = action(worker, again, "submit")
    send(qc, "/inspections", sample(waiting), expect=409)
    action(qc, second, "complete", 409)
    send(qc, "/inspections", sample(second))
    done = action(qc, second, "complete")
    assert done["completed_at"] and done["status"] == "completed"
    action(b, done, "start", 409)
    send(b, "/inspections", sample(done), expect=409)
    detail = get(qc, path)
    assert len(detail["inspections"]) == 3
    assert [e["seq"] for e in detail["events"]] == list(range(1, 10))
    assert detail["events"][5]["reason"] == "polish"
    assert get(qc, "/factory")["orders"][0]["passed"] == 2
    get(qa, path, 404)
    assert get(qa, "/factory")["orders"] == []


def test_cancel_master_audit(shop):
    b, refs, ids = shop
    o = prepare(b, refs, ids["jim"])
    send(b, "/inspections", sample(o, "NG"))
    returned = action(b, o, "return", reason="wrong finish")
    action(b, returned, "cancel", 422)
    cancelled = action(b, returned, "cancel", reason="withdrawn")
    action(b, cancelled, "start", 409)
    assert get(b, "/orders/" + o["id"])["inspections"][0]["result"] == "NG"
    assert get(b, "/factory")["orders"][0]["samples"] == 1
    resp = b.put(
        base + "/masters/products",
        json={"code": "AB", "name": "retired", "active": False},
    )
    assert resp.json()["id"] == refs["product_id"]
    send(
        b,
        "/orders",
        {**refs, "quantity": 2, "due_at": o["due_at"], "order_no": "WO-2"},
        expect=404,
    )
    audit = get(b, "/audit")
    assert audit[0]["request_id"] == resp.headers["x-request-id"]
    assert audit[0]["before_data"]["active"] and not audit[0]["after_data"]["active"]
    assert audit[0]["actor_login"] == "chief"
    assert any(a["action"] == "cancel" for a in audit)
    assert "password_hash" not in str(audit)
    lead = person("lead")
    get(lead, "/audit", 403)
    send(person("qc"), "/masters/customers", {"code": "X", "name": "Y"}, "put", 403)
    for sql in (
        "delete from audit_log",
        "update audit_log set action='fake'",
        "truncate audit_log",
        "delete from order_events",
        "delete from inspections",
    ):
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            api.engine.begin() as c,
        ):
            scope(c, o["tenant_id"])
            c.execute(text(sql))


def test_aoi(shop):
    b, refs, ids = shop
    o = prepare(b, refs, ids["jim"])
    data = stamp(sample(o), o)
    send(b, "/aoi/inspections", data, expect=401)
    send(person("lead"), "/keys/rotate", expect=403)
    key = send(b, "/keys/rotate")["token"]
    aoi(key + "x", data, 401)
    aoi("invalid", data, 401)
    aoi(key, stamp(data, o, -timedelta(microseconds=1)), 422)
    aoi(key, {**data, "inspected_at": "2020-01-01T00:00:00Z"}, 422)
    aoi(key, {**data, "inspected_at": "2026-01-01T00:00:00"}, 422)
    aoi(
        key,
        {
            **data,
            "inspected_at": stamp(data, o, timedelta(minutes=5))["inspected_at"],
        },
        422,
    )
    first = aoi(key, data)
    assert aoi(key, data) == first
    aoi(key, {**data, "result": "NG", "defect_code": "x"}, 409)
    nextkey = send(b, "/keys/rotate")["token"]
    assert len(get(b, "/keys")) == 2
    assert aoi(key, data) == aoi(nextkey, data)
    with owner.begin() as c:
        assert (
            c.scalar(
                text("select count(*) from api_keys where digest=:key"), {"key": key}
            )
            == 0
        )
        assert c.scalar(
            text(
                "select abs(extract(epoch from (valid_until-clock_timestamp()))-600)<20 from api_keys where slot='previous'"
            )
        )
        c.execute(
            text(
                "update api_keys set valid_until=clock_timestamp() where slot='previous'"
            )
        )
    aoi(key, data, 401)
    latest = send(b, "/keys/rotate")["token"]
    aoi(key, data, 401)
    action(b, o, "complete")
    assert aoi(latest, data) == first
    send(b, "/keys/revoke")
    assert get(b, "/keys") == []
    for revoked in (nextkey, latest):
        aoi(revoked, data, 401)
    audit = get(b, "/audit")
    assert key not in str(audit) and "digest" not in str(audit)
    assert any(a["actor"].startswith("key:") for a in audit)


def test_clock(monkeypatch):
    now = datetime.now(UTC)
    for seconds in (119, 120, 121):
        assert factory.clock_ok(now + timedelta(seconds=seconds), now) == (
            seconds <= 120
        )
    monkeypatch.setattr(factory, "tolerance", 0)
    assert not factory.clock_ok(now + timedelta(microseconds=1), now)


def test_cross_tenant(shop):
    b, refs, ids = shop
    o = prepare(b, refs, ids["jim"])
    with owner.begin() as c:
        beta = c.scalar(
            text("insert into tenants(slug,name) values('beta','Beta') returning id")
        )
        c.execute(
            text(
                "insert into users(tenant_id,login,role,password_hash,must_change_password) values(:t,'chief','admin',:h,false)"
            ),
            {"t": beta, "h": hasher.hash(pw)},
        )
    outsider = browser()
    assert login(outsider, company="beta").status_code == 200
    get(outsider, "/orders/" + o["id"], 404)
    action(outsider, o, "return", 404, reason="x")
    assert get(outsider, "/factory")["orders"] == []
    send(
        outsider,
        "/orders",
        {**refs, "order_no": "WO-1", "due_at": o["due_at"], "quantity": 2},
        expect=404,
    )
    key = send(outsider, "/keys/rotate")["token"]
    aoi(key, stamp(sample(o), o), 404)
    twin = create(outsider, masters(outsider))
    action(outsider, twin, "assign", 404, assignee_id=ids["jim"])
    assert o["id"] not in str(get(outsider, "/audit"))
    with api.engine.begin() as c:
        scope(c, beta)
        for table in (
            "work_orders",
            "products",
            "order_events",
            "audit_log",
            "stations",
            "customers",
        ):
            assert (
                c.scalar(
                    text(f"select count(*) from {table} where tenant_id=:t"),
                    {"t": o["tenant_id"]},
                )
                == 0
            )
    with pytest.raises(IntegrityError), api.engine.begin() as c:
        scope(c, beta)
        c.execute(
            text("update work_orders set product_id=:p where id=:id"),
            {"p": refs["product_id"], "id": twin["id"]},
        )


def test_concurrent_decision(shop):
    b, refs, ids = shop
    o = prepare(b, refs, ids["jim"])
    token = send(b, "/keys/rotate")["token"]
    ok = stamp(sample(o), o)
    with ThreadPoolExecutor(2) as pool:
        first, second = pool.map(lambda _: aoi(token, ok), range(2))
        assert first == second
        ng = pool.submit(
            browser().post,
            base + "/aoi/inspections",
            headers={"authorization": "Bearer " + token},
            json=stamp(sample(o, "NG"), o),
        )
        done = pool.submit(
            b.post,
            base + "/orders/" + o["id"] + "/actions",
            json={"version": o["version"], "action": "complete"},
        )
        assert sorted([done.result().status_code, ng.result().status_code]) == [
            200,
            409,
        ]
    data = get(b, "/orders/" + o["id"])
    assert (data["order"]["status"], len(data["inspections"])) in [
        ("waiting", 2),
        ("completed", 1),
    ]


def test_invalid_transitions(shop):
    b, refs, ids = shop

    def reject(o, allowed):
        for a in {"assign", "start", "submit", "return", "complete", "cancel"} - set(
            allowed
        ):
            action(b, o, a, 409)
        assert len(get(b, "/orders/" + o["id"])["events"]) == o["version"]

    pending = create(b, refs)
    reject(pending, ["assign", "start", "cancel"])
    assigned = action(b, pending, "assign", assignee_id=ids["jim"])
    running = action(b, assigned, "start")
    reject(running, ["submit"])
    waiting = action(b, running, "submit")
    reject(waiting, ["return", "complete"])
    send(b, "/inspections", sample(waiting, "NG"))
    returned = action(b, waiting, "return", reason="recheck")
    reject(returned, ["assign", "start", "cancel"])
    reject(action(b, returned, "cancel", reason="withdrawn"), [])
    another = create(b, refs, "WO-2")
    reassigned = action(b, another, "assign", assignee_id=ids["jim"])
    final = action(b, action(b, reassigned, "start"), "submit")
    send(b, "/inspections", sample(final))
    reject(action(b, final, "complete"), [])


@pytest.mark.parametrize("returned", [False, True])
def test_cancel_permissions(shop, returned):
    b, refs, ids = shop
    worker, qc = person("jim"), person("qc")
    o = action(b, create(b, refs), "assign", assignee_id=ids["jim"])
    if returned:
        o = action(worker, action(worker, o, "start"), "submit")
        send(qc, "/inspections", sample(o, "NG"))
        o = action(qc, o, "return", reason="polish")
    path = "/orders/" + o["id"]
    before = get(b, path)
    for denied in (worker, qc):
        action(denied, o, "cancel", 403, reason="withdrawn")
        assert get(b, path) == before
    cancelled = action(person("lead"), o, "cancel", reason="withdrawn")
    assert cancelled["status"] == "cancelled"
    after = get(b, path)
    assert after["inspections"] == before["inspections"]
    assert after["events"][:-1] == before["events"]
    last = after["events"][-1]
    assert (last["action"], last["reason"], last["actor"], last["seq"]) == (
        "cancel",
        "withdrawn",
        "lead",
        o["version"] + 1,
    )


@pytest.mark.parametrize("name", ["jim", "qc"])
def test_deny_planning(shop, name):
    b, refs, ids = shop
    denied = person(name)
    o = action(b, create(b, refs), "assign", assignee_id=ids["jim"])
    send(
        denied,
        "/orders",
        {**refs, "order_no": "WO-2", "quantity": 1, "due_at": o["due_at"]},
        expect=403,
    )
    action(denied, o, "assign", 403, assignee_id=ids["sam"])


@pytest.mark.parametrize("name", ["jim", "lead"])
def test_deny_quality(shop, name):
    b, refs, ids = shop
    denied = person(name)
    o = prepare(b, refs, ids["jim"])
    send(denied, "/inspections", sample(o), expect=403)
    send(b, "/inspections", sample(o))
    action(denied, o, "complete", 403)
    send(b, "/inspections", sample(o, "NG"))
    action(denied, o, "return", 403, reason="polish")


def wait_for_blocked_requests(c, count):
    # Follow the blocking chain to this transaction, including advisory-lock waiters.
    query = text("""
        with recursive blocked(pid) as (
          select pg_backend_pid()
          union
          select a.pid from pg_stat_activity a join blocked b
            on b.pid = any(pg_blocking_pids(a.pid))
          where a.datname=current_database()
        ) select count(*)-1 from blocked
    """)
    deadline = monotonic() + 10
    while monotonic() < deadline:
        c.execute(text("select pg_stat_clear_snapshot()"))
        if c.scalar(query) == count:
            return
        sleep(0.02)
    pytest.fail(f"Expected {count} blocked requests")


def test_locked_version(shop, clean):
    b, refs, ids = shop
    o = action(b, create(b, refs), "assign", assignee_id=ids["jim"])
    worker = person("jim")
    lead = SimpleNamespace(tenant_id=clean, id=ids["lead"], role="supervisor")
    with ThreadPoolExecutor(1) as pool:
        with owner.begin() as c:
            c.execute(
                text("select id from work_orders where id=:id for update"),
                {"id": o["id"]},
            )
            stale = pool.submit(action, worker, o, "start", 409)
            wait_for_blocked_requests(c, 1)
            factory.advance(
                c,
                lead,
                o["id"],
                factory.Command(
                    action="cancel", version=o["version"], reason="withdrawn"
                ),
            )
        stale.result()
    detail = get(b, "/orders/" + o["id"])
    assert detail["order"]["status"] == "cancelled"
    assert [e["action"] for e in detail["events"]] == ["create", "assign", "cancel"]


def test_locked_replay(shop):
    b, refs, ids = shop
    o = prepare(b, refs, ids["jim"])
    token = send(b, "/keys/rotate")["token"]
    body = stamp(sample(o), o)
    with ThreadPoolExecutor(2) as pool:
        with owner.begin() as c:
            c.execute(
                text("select id from work_orders where id=:id for update"),
                {"id": o["id"]},
            )
            first, second = [pool.submit(aoi, token, body) for _ in range(2)]
            wait_for_blocked_requests(c, 2)
        assert first.result() == second.result()
    assert len(get(b, "/orders/" + o["id"])["inspections"]) == 1


def test_audit_every_entity(shop):
    b, _, ids = shop
    actor = "user:" + get(b, "/me")["id"]

    def audited(response, entity, who=actor):
        assert response.is_success
        matches = [
            row
            for row in get(b, "/audit")
            if row["entity"] == entity
            and row["request_id"] == response.headers["x-request-id"]
        ]
        assert len(matches) == 1, entity
        row = matches[0]
        assert row["actor"] == who and row["target"] == row["after_data"]["id"]
        assert row["before_data"] != row["after_data"]
        assert (
            row["target_login"] == "newuser"
            if entity == "users"
            else row["target_login"] is None
        )
        return row["target"]

    refs = {}
    for kind, field in factory.kinds.items():
        response = b.put(base + "/masters/" + kind, json={"code": "CD", "name": kind})
        refs[field] = audited(response, kind)
        assert refs[field] == response.json()["id"]
    audited(
        b.post(base + "/users", json={"login": "newuser", "role": "operator"}), "users"
    )
    created = b.post(
        base + "/orders",
        json={
            **refs,
            "order_no": "A-1",
            "quantity": 1,
            "due_at": "2027-01-01T00:00:00Z",
        },
    )
    assert audited(created, "work_orders") == created.json()["id"]
    event_id = audited(created, "order_events")
    assert get(b, "/orders/" + created.json()["id"])["events"][0]["id"] == event_id
    assigned = action(b, created.json(), "assign", assignee_id=ids["jim"])
    waiting = action(b, action(b, assigned, "start"), "submit")
    key = b.post(base + "/keys/rotate")
    kid = audited(key, "api_keys")
    inspection = browser().post(
        base + "/aoi/inspections",
        json=stamp(sample(waiting), waiting),
        headers={"Authorization": "Bearer " + key.json()["token"]},
    )
    assert audited(inspection, "inspections", "key:" + kid) == inspection.json()["id"]
    for row in get(b, "/audit"):
        for data in (row["before_data"], row["after_data"]):
            assert {"digest", "password_hash", "fingerprint"}.isdisjoint(data or {})


@pytest.mark.parametrize("machine", [False, True], ids=["session", "aoi"])
def test_body_limit(shop, machine):
    b, refs, ids = shop
    o = prepare(b, refs, ids["jim"])
    headers = {"content-type": "application/json"}
    if machine:
        token = send(b, "/keys/rotate")["token"]
        b = browser()
        headers["authorization"] = "Bearer " + token
    path = base + ("/aoi/inspections" if machine else "/inspections")
    limit = api.configured_limit()

    def payload(size):
        data = sample(o)
        return (
            json.dumps(stamp(data, o) if machine else data).encode().ljust(size, b" ")
        )

    accepted = b.post(path, content=payload(limit), headers=headers)
    assert accepted.status_code == 200
    excess = payload(limit + 1)
    oversized = b.post(path, content=excess, headers=headers)

    async def chunks():
        yield excess[:limit]
        yield excess[limit:]

    async def streamed():
        transport = httpx.ASGITransport(app=api.app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url=str(b.base_url),
            headers=b.headers,
            cookies=b.cookies,
        ) as client:
            return await client.post(path, headers=headers, content=chunks())

    chunked = asyncio.run(streamed())
    assert "content-length" not in chunked.request.headers
    assert oversized.request.headers["content-length"] == str(limit + 1)
    for response in (oversized, chunked):
        assert response.status_code == 413
        assert response.json() == {"detail": "payload_too_large"}
        assert response.headers["x-request-id"]
    assert len(get(shop[0], "/orders/" + o["id"])["inspections"]) == 1
