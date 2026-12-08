import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from yolab_workorder import api, cli, server
from yolab_workorder.identity import hasher, production, scope

owner = create_engine(os.environ["MIGRATION_URL"])
base = "/api/v1"
pw = "Ceramic-lot-0457"


def browser():
    return TestClient(api.app, headers={"origin": api.origin})


def login(client, company="alpha", name="chief", password=pw):
    response = client.post(
        base + "/login", json={"company": company, "login": name, "password": password}
    )
    if response.status_code == 200:
        client.headers["x-csrf-token"] = response.json()["csrf"]
    return response


@pytest.fixture(autouse=True)
def clean():
    assert os.getenv("APP_ENV") == "test"
    assert owner.url.database == api.engine.url.database == "yolab_workorder_test"
    with owner.begin() as c:
        assert c.scalar(text("select current_database()")) == "yolab_workorder_test"
        c.execute(
            text(
                "truncate jobs,tenants,users,sessions,login_limits,demo_marker,products,stations,customers,work_orders,order_events,inspections,api_keys,audit_log"
            )
        )
        t = c.scalar(
            text("insert into tenants(slug,name) values('alpha','Alpha') returning id")
        )
        c.execute(
            text(
                "insert into users(tenant_id,login,role,password_hash,must_change_password) values(:t,'chief','admin',:h,false)"
            ),
            {"t": t, "h": hasher.hash(pw)},
        )
    return t


def admin():
    b = browser()
    assert login(b).status_code == 200
    return b


def test_isolation(clean, capsys):
    cli.main(["create-tenant", "--slug", "beta", "--admin", "chief"])
    other = browser()
    result = login(other, "beta", "chief", capsys.readouterr().out.strip())
    assert result.status_code == 200
    oid = result.json()["id"]
    b = admin()
    rows = b.get(base + "/users").json()
    assert len(rows) == 1 and oid != rows[0]["id"]
    assert (
        b.patch(
            base + "/users/" + oid, json={"role": "operator", "active": False}
        ).status_code
        == 404
    )
    assert b.post(base + "/users/" + oid + "/reset").status_code == 404
    assert (
        b.post(
            base + "/users",
            json={"login": "evil", "tenant_id": str(clean), "role": "admin"},
        ).status_code
        == 422
    )
    assert other.get(base + "/me").json()["role"] == "admin"
    with owner.connect() as c:
        beta = c.scalar(text("select id from tenants where slug='beta'"))
    with api.engine.connect() as c:
        with c.begin():
            assert not c.scalar(
                text(
                    "select rolsuper or rolbypassrls from pg_roles where rolname=current_user"
                )
            )
            assert c.scalar(text("select count(*) from users")) == 0
            scope(c, clean)
            assert c.scalar(text("select count(*) from users")) == 1
            assert c.scalar(text("select count(*) from sessions")) == 1
            assert (
                c.execute(
                    text("update users set active=false where id=:id"), {"id": oid}
                ).rowcount
                == 0
            )
        with c.begin():
            assert c.scalar(text("select count(*) from users")) == 0
        with pytest.raises(DBAPIError, match="row-level security"), c.begin():
            scope(c, clean)
            c.execute(
                text(
                    "insert into users(tenant_id,login,role,password_hash,must_change_password) values(:t,'bad','admin','x',false)"
                ),
                {"t": beta},
            )
        with pytest.raises(IntegrityError), c.begin():
            scope(c, clean)
            c.execute(
                text(
                    "insert into sessions(tenant_id,user_id,digest,restricted,expires_at) values(:t,:u,'invalid',false,now())"
                ),
                {"t": clean, "u": oid},
            )


@pytest.mark.parametrize("role", ["operator", "inspector", "supervisor"])
def test_rbac(role):
    b = admin()
    account = {"login": "worker", "role": role}
    temp = b.post(base + "/users", json=account).json()["temporary"]
    assert b.post(base + "/users", json=account).status_code == 409
    uid = b.get(base + "/users").json()[1]["id"]
    u = browser()
    assert login(u, name="worker", password=temp).json()["restricted"]
    assert u.get(base + "/users").status_code == 403
    assert (
        u.post(base + "/password", json={"password": "password1234"}).status_code == 422
    )
    assert u.post(base + "/password", json={"password": pw}).status_code == 200
    assert u.get(base + "/me").status_code == 401
    assert login(u, name="worker").status_code == 200
    assert u.get(base + "/users").status_code == 403
    assert u.post(base + "/users", json=account).status_code == 403
    assert (
        u.patch(
            base + "/users/" + uid, json={"role": "admin", "active": True}
        ).status_code
        == 403
    )
    assert u.post(base + "/users/" + uid + "/reset").status_code == 403
    assert (
        b.patch(
            base + "/users/" + uid, json={"role": "admin", "active": True}
        ).status_code
        == 200
    )
    assert u.get(base + "/me").status_code == 401
    assert login(u, name="worker").json()["role"] == "admin"
    assert (
        b.patch(
            base + "/users/" + uid, json={"role": "admin", "active": False}
        ).status_code
        == 200
    )
    assert u.get(base + "/me").status_code == 401
    assert login(u, name="worker").status_code == 401


def test_sessions():
    b = admin()
    uid = b.get(base + "/me").json()["id"]
    assert (
        b.patch(
            base + "/users/" + uid, json={"role": "operator", "active": True}
        ).status_code
        == 409
    )
    assert (
        b.post(base + "/logout", headers={"origin": "https://bad.test"}).status_code
        == 403
    )
    assert b.post(base + "/logout", headers={"x-csrf-token": "bad"}).status_code == 403
    assert (
        b.post(base + "/password", json={"current": "bad", "password": pw}).status_code
        == 403
    )
    assert (
        b.post(
            base + "/password",
            json={"current": pw, "password": "different-valid-password"},
        ).status_code
        == 200
    )
    assert b.get(base + "/me").status_code == 401
    assert login(b, password="different-valid-password").status_code == 200
    assert b.post(base + "/logout").status_code == 200
    assert b.get(base + "/me").status_code == 401
    assert "wo_session" not in b.cookies


def test_reset_and_race():
    b = admin()
    uid = b.get(base + "/me").json()["id"]
    temp = b.post(base + "/users/" + uid + "/reset").json()["temporary"]
    assert b.get(base + "/me").status_code == 401
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(lambda _: login(browser(), password=temp).status_code, range(2))
        )
    assert sorted(results) == [200, 401]


def test_expiry():
    b = admin()
    temp = b.post(base + "/users", json={"login": "expired", "role": "admin"}).json()[
        "temporary"
    ]
    with owner.begin() as c:
        c.execute(
            text(
                "update users set temporary_expires_at=now()-interval '16 minutes' where must_change_password"
            )
        )
        c.execute(text("update sessions set last_seen=now()-interval '31 minutes'"))
    assert login(browser(), name="expired", password=temp).status_code == 401
    assert b.get(base + "/me").status_code == 401


def test_limits():
    b = browser()
    assert login(TestClient(api.app)).status_code == 403
    for _ in range(5):
        assert login(b, password="bad").status_code == 401
    assert login(b).status_code == 429
    assert login(b, "missing").status_code == 401
    with owner.begin() as c:
        c.execute(text("update login_limits set attempts=30"))
    assert login(b, name="fresh").status_code == 429


def test_demo(tmp_path, monkeypatch):
    args = ["seed-demo", "--directory", str(tmp_path)]
    monkeypatch.delenv("DEMO_MODE", raising=False)
    with pytest.raises(RuntimeError):
        cli.main(args)
    monkeypatch.setenv("DEMO_MODE", "1")
    with pytest.raises(RuntimeError):
        cli.main(args)
    with owner.begin() as c:
        c.execute(text("insert into demo_marker values(true)"))
    cli.main(args)
    path = tmp_path / "demo-credentials.txt"
    first = path.read_text()
    cli.main(args)
    assert first == path.read_text()
    with owner.connect() as c:
        assert (
            c.scalar(
                text("""select count(*) from users where tenant_id=(select id from tenants where slug='demo')
            and not must_change_password and temporary_expires_at is null and temporary_used_at is null""")
            )
            == 4
        )
    with owner.begin() as c:
        c.execute(
            text(
                "update users set temporary_expires_at=now()-interval '20 minutes' where tenant_id=(select id from tenants where slug='demo')"
            )
        )
    for row in first.splitlines():
        company, user, password = row.split()
        assert login(browser(), company, user, password).json()["restricted"] is False
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(RuntimeError, match="forbidden"):
        cli.main(args)
    monkeypatch.delenv("DEMO_MODE")
    assert production()
    with pytest.raises(RuntimeError):
        cli.main(args)


def test_health(monkeypatch):
    b = browser()
    assert b.get("/live").json() == {"live": True}
    assert b.get("/ready").status_code == 200
    assert b.get("/metrics").status_code == 404
    assert base + "/users" in b.get("/openapi.json").json()["paths"]
    m = TestClient(api.management)
    monkeypatch.delenv("METRICS_TOKEN", raising=False)
    assert m.get("/metrics").status_code == 404
    calls = []
    monkeypatch.setattr(server.uvicorn, "run", lambda *a, **k: calls.append(k))
    server.serve()
    assert len(calls) == 1
    monkeypatch.setenv("METRICS_TOKEN", "fake-test-token")
    assert m.get("/metrics").status_code == 401
    assert (
        m.get("/metrics", headers={"authorization": "Bearer wrong"}).status_code == 401
    )
    assert (
        "http_requests_total"
        in m.get("/metrics", headers={"authorization": "Bearer fake-test-token"}).text
    )


def restricted_admin():
    a = admin()
    temp = a.post(base + "/users", json={"login": "second", "role": "admin"}).json()[
        "temporary"
    ]
    b = browser()
    result = login(b, name="second", password=temp)
    assert result.status_code == 200
    assert result.json()["role"] == "admin" and result.json()["restricted"]
    return b, a.get(base + "/me").json()["id"]


def test_restricted_admin_permissions():
    b, uid = restricted_admin()
    assert b.get(base + "/me").json()["restricted"]
    assert b.get(base + "/users").status_code == 403
    assert (
        b.post(
            base + "/users", json={"login": "unexpected", "role": "operator"}
        ).status_code
        == 403
    )
    assert (
        b.patch(
            base + "/users/" + uid, json={"role": "operator", "active": True}
        ).status_code
        == 403
    )
    assert b.post(base + "/users/" + uid + "/reset").status_code == 403
    assert b.post(base + "/password", json={"password": pw}).status_code == 200
    assert b.get(base + "/me").status_code == 401
    assert login(b, name="second").json()["restricted"] is False
    assert b.get(base + "/users").status_code == 200


def test_restricted_admin_logout():
    b, _ = restricted_admin()
    assert b.post(base + "/logout").status_code == 200
    assert b.get(base + "/me").status_code == 401


@pytest.mark.parametrize(("restricted", "minutes"), [(True, 5), (False, 720)])
def test_absolute_expiry(restricted, minutes):
    b = restricted_admin()[0] if restricted else admin()
    with owner.begin() as c:
        lifetime = c.scalar(
            text(
                "select extract(epoch from expires_at-last_seen) from sessions where restricted=:r"
            ),
            {"r": restricted},
        )
        assert abs(float(lifetime) - 60 * minutes) < 5
        c.execute(
            text(
                "update sessions set expires_at=now()-interval '1 second',last_seen=now() where restricted=:r"
            ),
            {"r": restricted},
        )
    assert b.get(base + "/me").status_code == 401
    assert (
        b.post(
            base + "/password", json={"password": "Some-other-secret-29"}
        ).status_code
        == 401
    )


def test_password_throttle():
    first, second = admin(), admin()
    payload = {"current": "nope", "password": "Test-alternative-428"}
    for _ in range(5):
        assert first.post(base + "/password", json=payload).status_code == 403
    assert (
        first.post(base + "/password", json={**payload, "current": pw}).status_code
        == 429
    )
    assert first.get(base + "/me").status_code == 401
    assert second.get(base + "/me").status_code == 200
    with owner.begin() as c:
        c.execute(text("update login_limits set started=now()-interval '16 minutes'"))
    assert (
        second.post(base + "/password", json={**payload, "current": pw}).status_code
        == 200
    )


def test_password_policy():
    b = admin()
    for weak in ("PASSWORD12345", "my-ALPHA-secret", "my-Chief-secret"):
        result = b.post(base + "/password", json={"current": pw, "password": weak})
        assert result.status_code == 422 and result.json()["detail"] == "weak_password"


def test_reads_do_not_wait_for_company_lock(clean):
    b = admin()
    with owner.begin() as c:
        api.serialize(c, clean)
        with ThreadPoolExecutor(1) as pool:
            try:
                for endpoint in ("/me", "/users"):
                    assert (
                        pool.submit(b.get, base + endpoint)
                        .result(timeout=5)
                        .status_code
                        == 200
                    )
            finally:
                c.rollback()


def test_head_matches_migrations():
    from pathlib import Path

    from alembic.script import ScriptDirectory

    directory = ScriptDirectory(str(Path(__file__).resolve().parents[1] / "alembic"))
    assert directory.get_heads() == [api.EXPECTED_HEAD]


def test_proxy_trust(monkeypatch):
    from ipaddress import ip_network

    from yolab_workorder.identity import digest

    b = TestClient(
        api.app,
        headers={
            "origin": api.origin,
            "X-Forwarded-For": "192.0.2.9, 203.0.113.4, 10.1.0.2",
        },
        client=("10.0.0.1", 123),
    )

    def expect_bucket(ip):
        assert login(b, password="wrong").status_code == 401
        with owner.begin() as c:
            assert (
                c.scalar(
                    text("select attempts from login_limits where bucket=:b"),
                    {"b": digest("ip:" + ip)},
                )
                == 1
            )
            c.execute(text("delete from login_limits"))

    monkeypatch.setattr(api, "TRUSTED_PROXIES", ())
    expect_bucket("10.0.0.1")
    monkeypatch.setattr(api, "TRUSTED_PROXIES", (ip_network("10.0.0.0/8"),))
    expect_bucket("203.0.113.4")
    b.headers["X-Forwarded-For"] = "invalid"
    expect_bucket("10.0.0.1")
    monkeypatch.setattr(api, "TRUSTED_PROXIES", (ip_network("192.0.2.0/24"),))
    b.headers["X-Forwarded-For"] = "192.0.2.1"
    expect_bucket("10.0.0.1")


def test_production_blocks_demo_import():
    import subprocess
    import sys
    from pathlib import Path

    result = subprocess.run(
        [sys.executable, "-c", "import yolab_workorder.api"],
        cwd=Path(__file__).resolve().parents[1] / "src",
        capture_output=True,
        check=False,
        env={
            **os.environ,
            "APP_ENV": "production",
            "DEMO_MODE": "1",
            "WEB_ORIGIN": "https://example.test",
        },
    )
    assert result.returncode != 0 and b"Demo forbidden in production" in result.stderr


def test_secure_cookie(monkeypatch):
    monkeypatch.setattr(api, "prod", True)
    monkeypatch.setattr(api, "COOKIE", "__Host-wo_session")
    b = TestClient(
        api.app, base_url="https://example.test", headers={"origin": api.origin}
    )
    cookie = login(b).headers["set-cookie"]
    assert cookie.startswith("__Host-wo_session=")
    assert all(
        mark in cookie for mark in ("Secure", "HttpOnly", "SameSite=lax", "Path=/")
    )
    assert "Domain=" not in cookie
    assert b.post(base + "/logout").status_code == 200
    assert "__Host-wo_session" not in b.cookies
