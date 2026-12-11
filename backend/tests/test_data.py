import csv
import io
import zipfile
from uuid import uuid4

import pytest
from sqlalchemy import text
from test_factory import action, create, get, person, prepare, sample, send, shop
from test_identity import base, browser, clean, cli, login, owner

from yolab_workorder import api, demo, imports, reports, worker
from yolab_workorder.identity import scope

__all__ = ["clean", "shop"]
head = b"order_no,product,station,customer,quantity,due_at\n"
line = b"WO-11,AB,AB,AB,12,2027-01-02T00:00:00+08:00\n"


def upload(b, data, kind="products", fmt="csv", status=202):
    r = b.post(
        base + f"/imports?kind={kind}&fmt={fmt}",
        content=data,
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r.status_code == status, r.text[:100]
    return "/jobs/" + r.json().get("id", "")


def ready(b, path):
    assert worker.tick(api.engine)
    job = get(b, path)
    assert job["state"] == "ready", job["state"]
    return job["result"]


def period(b, start="2020-01-01", end="2099-12-31", **params):
    return (
        "/jobs/"
        + send(
            b,
            "/reports",
            {"start": start, "end": end, "request_id": str(uuid4()), **params},
            expect=202,
        )["id"]
    )


def test_import(shop):
    b, _, _ = shop
    data = "code,name\n001,精密環\n".encode("utf-8-sig")
    path = upload(b, data)
    assert upload(b, data) == path
    assert ready(b, path)["preview"][0]["code"] == "001"
    assert len(get(b, "/factory")["products"]) == 1
    get(person("lead"), path, 404)
    send(person("lead"), path + "/confirm", expect=404)
    assert send(b, path + "/confirm") == {"count": 1}
    send(b, path + "/confirm", expect=409)
    assert get(b, "/factory")["products"][0]["code"] == "001"
    path = upload(b, head + line, "orders")
    assert not ready(b, path)["issues"]
    send(b, path + "/confirm")
    o = get(b, "/factory")["orders"][0]
    assert get(b, "/orders/" + o["id"])["events"][0]["action"] == "create"
    path = upload(b, head + line + line.replace(b"11", b"22"), "orders")
    assert ready(b, path)["issues"][0]["code"] == "DUPLICATE"
    send(b, path + "/confirm", expect=409)
    assert len(get(b, "/factory")["orders"]) == 1


def test_recheck(shop):
    b, _, _ = shop
    path = upload(b, head + line, "orders")
    ready(b, path)
    send(b, "/masters/stations", {"code": "AB", "name": "off", "active": False}, "put")
    send(b, path + "/confirm", expect=409)
    assert not get(b, "/factory")["orders"]
    path = upload(
        b, head + line.replace(b",12,", b",0,").replace(b"2027", b"bad"), "orders"
    )
    assert {x["column"] for x in ready(b, path)["issues"]} == {
        "quantity",
        "due_at",
        "station",
    }
    upload(person("qc"), head + line, "orders", status=403)
    upload(b, b"x" * (5242881), status=413)
    path = upload(b, b"x" * 5242880)
    assert ready(b, path)["issues"]
    assert not worker.tick(api.engine)


@pytest.mark.parametrize(
    ("suffix", "names"), [("", ("start", "end")), ("?lang=en", ("Start", "End"))]
)
def test_summary_csv_dates(shop, suffix, names):
    client, _, _ = shop
    dates = ("2026-10-01", "2026-10-31")
    path = period(client, *dates)
    ready(client, path)
    response = client.get(base + path + "/csv/summary" + suffix)
    header, values = csv.reader(io.StringIO(response.content.decode("utf-8-sig")))
    index = header.index(names[0])
    assert header[index : index + 2] == list(names)
    assert values[index : index + 2] == list(dates)


def test_report(shop):
    b, refs, ids = shop
    o = prepare(b, refs, ids["jim"])
    send(b, "/inspections", sample(o, "NG"))
    action(b, action(b, o, "return", reason="defect"), "cancel", reason="withdrawn")
    for i in range(5):
        create(b, refs, "T" + str(i))
    with owner.begin() as c:
        c.execute(
            text("""update work_orders set due_at=case order_no
          when 'T4' then '2019-01-01'::timestamptz when 'T0' then now()-interval '1 day'
          when 'T1' then now()-interval '1 day' else now()+interval '1 day' end,
          completed_at=case when order_no in ('T0','T3','T4') then now()-interval '2 days' end,
          status=case when order_no in ('T0','T3','T4') then 'completed' else status end where order_no like 'T%'""")
        )
        c.execute(
            text("update work_orders set due_at='2026-10-01 00:00:00Z' where id=:id"),
            {"id": o["id"]},
        )
        c.execute(text("update inspections set inspected_at='2026-10-01 16:00:00Z'"))
    path = period(b)
    result = ready(b, path)
    summary = result["summary"][0]
    assert summary["eligible"] == 3 and summary["on_time_pct"] == 66.67
    assert result["details"][0]["status"] == "cancelled"
    assert result["trend"][0]["label"] == "2026-10-02"
    assert result["products"][0]["ng"] == result["stations"][0]["ng"] == 1
    assert result["summary"][0]["yield_pct"] == 0
    empty = ready(b, period(b, "2026-10-01", "2026-10-01"))
    assert empty["summary"][0]["yield_pct"] is None
    with owner.begin() as c:
        c.execute(text("update inspections set inspected_at='2026-09-30 16:30:00Z'"))
    first_day = ready(b, period(b, "2026-10-01", "2026-10-01"))
    assert [row["day"] for row in first_day["details"]] == ["2026-10-01"]
    assert ready(b, period(b, product_id=str(uuid4())))["details"] == []
    url = base + path + "/csv/details"
    assert "cancelled" in b.get(url).text
    english = b.get(url + "?lang=en").content.decode("utf-8-sig").splitlines()
    assert "Order number" in english[0] and "Defect code" in english[0]
    assert english[1:] == b.get(url).content.decode("utf-8-sig").splitlines()[1:]
    assert person("lead").get(url).status_code == 404
    assert person("jim").get(url).status_code == 403


def test_revoke(shop, clean, capsys):
    b, _, ids = shop
    lead = person("lead")
    path = period(lead)
    ready(lead, path)
    cli.main(["create-tenant", "--slug", "beta", "--admin", "chief"])
    other = browser()
    assert login(other, "beta", "chief", capsys.readouterr().out.strip()).is_success
    get(other, path, 403)
    send(other, "/password", {"password": "Cross-test-sample-195"})
    assert login(other, "beta", "chief", "Cross-test-sample-195").is_success
    get(other, path, 404)
    get(other, path + "/csv/summary", 404)
    with api.engine.begin() as c:
        assert c.scalar(text("select count(*) from jobs")) == 0
        scope(c, clean)
        assert c.scalar(text("select count(*) from jobs")) == 1
    queued = period(lead)
    send(b, "/users/" + ids["lead"], {"active": True, "role": "operator"}, "patch")
    assert lead.get(base + path + "/csv/summary").status_code in (401, 403)
    assert worker.tick(api.engine)
    with owner.begin() as c:
        assert (
            c.scalar(
                text("select state from jobs where id=:id"),
                {"id": queued.split("/")[-1]},
            )
            == "failed"
        )


def test_leases(shop, monkeypatch):
    b, _, _ = shop
    path = period(b)

    def expire():
        with owner.begin() as c:
            c.execute(text("update jobs set available=now()-interval '1 second'"))

    first = worker.claim(api.engine)
    assert not worker.claim(api.engine)
    expire()
    assert not worker.process(api.engine, first)
    assert get(b, path)["state"] == "running"
    second = worker.claim(api.engine)
    assert not worker.process(api.engine, first)
    assert worker.process(api.engine, second)
    assert get(b, path)["state"] == "ready"
    path = period(b)

    def fail(*args):
        raise KeyError("private")

    monkeypatch.setattr(worker, "compute", fail)
    for state in ["queued", "queued", "failed"]:
        assert worker.tick(api.engine)
        assert get(b, path)["state"] == state
        expire()
    with owner.begin() as c:
        c.execute(text("update jobs set expires=now()"))
    assert not worker.tick(api.engine)
    get(b, path, 404)


def xlsx(extra="", cell="", book="<sheet/>"):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", f"<workbook><sheets>{book}</sheets></workbook>")
        z.writestr("xl/sharedStrings.xml", "<sst><si><t>name</t></si></sst>")
        z.writestr(
            "xl/worksheets/sheet1.xml",
            f"""<worksheet><sheetData>
        <row r="1"><c r="A1" t="inlineStr"><is><t>code</t></is></c><c r="B1" t="s"><v>0</v></c></row>
        <row r="2"><c r="A2" t="str"><v>001</v></c><c r="B2" t="inlineStr">{cell}<is><t>輪</t></is></c></row>
        </sheetData></worksheet>""",
        )
        if extra:
            z.writestr(extra, '<Relationship TargetMode="External"/>')
    return out.getvalue()


def test_files(shop, monkeypatch):
    b, _, _ = shop
    path = upload(b, xlsx(), "stations", "xlsx")
    assert ready(b, path)["preview"][0]["name"] == "輪"
    send(b, path + "/confirm")
    for data in (
        b"not a zip",
        xlsx("xl/vbaProject.bin"),
        xlsx("_rels/.rels"),
        xlsx(cell="<f>1</f>"),
        xlsx(book="<sheet/><sheet/>"),
    ):
        assert imports.preview(None, None, data, "xlsx", "products")[1]
    monkeypatch.setattr(imports, "MAX_EXPANDED", 100)
    assert imports.preview(None, None, xlsx(), "xlsx", "products")[1]
    for raw, code in [
        ("code,name\n001,測試".encode("cp950"), "CSV_INVALID_ENCODING"),
        (b"code,code", "HEADERS"),
        (b"code,name\n001,", "INVALID_CELL"),
        (b"code,name\n001,=x", "INVALID_CELL"),
        (b"code,name\nx", "WIDTH"),
        (b"", "EMPTY"),
        (b"," * 51, "LIMIT"),
        (b"code,name\n" + b"a,b\n" * 10001, "LIMIT"),
    ]:
        assert imports.preview(None, None, raw, "csv", "products")[1][0]["code"] == code
    for char in "=+-@":
        assert reports.safe(" \t\u200b" + char + "A").startswith("'")
    assert '"a,""b"' in reports.export([{"name": 'a,"b'}]).decode()
    assert (
        reports.group(
            [{"day": "A", "result": "NG"}, {"day": "A", "result": "OK"}], "day"
        )[0]["yield_pct"]
        == 50
    )


def test_pages(shop):
    b, refs, _ = shop
    for n in range(26):
        create(b, refs, f"WORK-{n:03}")
    first = get(b, "/factory")
    assert len(first["orders"]) == 25 and first["more"]
    second = get(b, "/factory?page=2")
    assert not second["more"] and len(second["orders"]) == 1
    assert second["orders"][0]["id"] not in [r["id"] for r in first["orders"]]
    query = (
        "/factory?q=work-005&status=pending&start=2027-01-01&end=2027-01-01&station="
        + refs["station_id"]
    )
    assert len(get(b, query)["orders"]) == 1
    assert not get(person("jim"), query)["orders"]
    assert not get(b, "/factory?end=2026-12-31")["orders"]
    get(b, "/factory?page=0", 422)


def test_two_demos(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    with owner.begin() as c:
        c.execute(text("insert into demo_marker values(true)"))
    args = ["seed-demo", "--directory", str(tmp_path)]
    cli.main(args)
    cli.main(args)
    groups = []
    for line in (tmp_path / "demo-credentials.txt").read_text().splitlines():
        slug, name, password = line.split()
        if name != "admin":
            continue
        b = browser()
        assert login(b, slug, name, password).is_success
        data = get(b, "/factory")
        assert len(data["orders"]) == 6
        prefix = "星禾" if slug == "demo" else "澄月"
        assert {p["name"] for p in data["products"]} == {
            prefix + "精密定位環",
            prefix + "耐磨導套",
        }
        groups.append({o["order_no"]: o["id"] for o in data["orders"]})
    assert len(groups) == 2 and groups[0].keys() == groups[1].keys()
    assert set(groups[0].values()).isdisjoint(groups[1].values())


def test_import_retry_key(shop):
    b, _, _ = shop
    path = base + "/imports?kind=customers&fmt=csv&request_id=" + str(uuid4())

    def post(raw):
        return b.post(
            path, content=raw, headers={"content-type": "application/octet-stream"}
        )

    raw = b"code,name\nA,Sample"
    first = post(raw)
    assert first.status_code == 202 and post(raw).json() == first.json()
    assert post(raw + b"2").status_code == 409
    result = ready(b, "/jobs/" + first.json()["id"])
    assert result["count"] == 1


def test_quality_snapshot(shop):
    b, refs, ids = shop
    o = prepare(b, refs, ids["jim"])
    send(b, "/inspections", sample(o, "NG"))
    action(b, action(b, o, "return", reason="bad"), "cancel", reason="stop")
    assigned = action(b, create(b, refs, "WO-GOOD"), "assign", assignee_id=ids["jim"])
    waiting = action(b, action(b, assigned, "start"), "submit")
    send(b, "/inspections", sample(waiting))
    path = period(b, station_id=refs["station_id"])
    result = ready(b, path)
    assert result["summary"][0]["yield_pct"] == 50
    assert result["products"][0]["ng"] == result["stations"][0]["ng"] == 1
    send(b, "/inspections", sample(waiting))
    assert get(b, path)["result"] == result
    assert b.get(base + path + "/csv/details").content == reports.export(
        result["details"]
    )
    assert ready(b, period(b))["summary"][0]["yield_pct"] == 66.67


def test_sheetjs_content_types():
    def package(declaration):
        out = io.BytesIO(xlsx())
        with zipfile.ZipFile(out, "a") as z:
            z.writestr("[Content_Types].xml", f"<Types>{declaration}</Types>")
        return out.getvalue()

    plain = package(
        '<Default Extension="bin" ContentType="application/vnd.ms-excel.sheet.binary.macroEnabled.main"/>'
    )
    assert imports.parse(plain, "xlsx", "products") == (
        [(2, {"code": "001", "name": "輪"})],
        [],
    )
    macro = package(
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.ms-excel.sheet.macroEnabled.main+xml"/>'
    )
    assert imports.preview(None, None, macro, "xlsx", "products")[1]


def test_expansion_budget(shop, monkeypatch):
    b, _, _ = shop
    out = io.BytesIO(xlsx())
    with zipfile.ZipFile(out, "a", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("docProps/padding.dat", bytes(8192))
    payload = out.getvalue()
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        size = sum(len(archive.read(name)) for name in archive.namelist())
    assert len(payload) < size
    monkeypatch.setattr(imports, "MAX_EXPANDED", size - 1)
    denied = upload(b, payload, "stations", "xlsx")
    assert [x["code"] for x in ready(b, denied)["issues"]] == ["INVALID_FILE"]
    send(b, denied + "/confirm", expect=409)
    assert [s["code"] for s in get(b, "/factory")["stations"]] == ["AB"]
    monkeypatch.setattr(imports, "MAX_EXPANDED", size)
    accepted = upload(b, payload, "customers", "xlsx")
    assert ready(b, accepted)["issues"] == []
    assert send(b, accepted + "/confirm") == {"count": 1}


def test_defect_ranking():
    data = [
        {"product": p, "station": s, "result": "NG"}
        for p, s in [("C", "Z"), ("B", "Y"), ("A", "X"), ("B", "Y")]
    ]
    for key, expected in [("product", ["B", "A", "C"]), ("station", ["Y", "X", "Z"])]:
        assert [r["label"] for r in reports.group(data, key)] == expected


def test_dtd_rejected(shop):
    b, _, _ = shop
    data = io.BytesIO(xlsx())
    with zipfile.ZipFile(data, "a") as archive:
        archive.writestr("docProps/custom.xml", "<!DOCTYPE root><root/>")
    path = upload(b, data.getvalue(), "products", "xlsx")
    assert ready(b, path)["issues"] == [imports.issue(1, "", "INVALID_FILE")]


def test_worker_loop_recovers(monkeypatch, caplog):
    attempts = iter(
        [ConnectionError("private connection detail"), False, KeyboardInterrupt()]
    )
    waits = []

    def tick(engine):
        result = next(attempts)
        if isinstance(result, BaseException):
            raise result
        return result

    monkeypatch.setattr(worker, "tick", tick)
    monkeypatch.setattr(worker.time, "sleep", waits.append)
    with pytest.raises(KeyboardInterrupt):
        worker.main()
    assert (
        waits == [1, 1]
        and "ConnectionError" in caplog.text
        and "private connection detail" not in caplog.text
    )


def test_expired_retry_without_worker(shop):
    b, _, _ = shop
    data = b"code,name\n1,test"
    old = upload(b, data)
    with owner.begin() as c:
        c.execute(
            text("update jobs set expires=now() where id=:id"),
            {"id": old.split("/")[-1]},
        )
    fresh = upload(b, data)
    assert fresh != old and upload(b, data) == fresh
    get(b, old, 404)
    assert ready(b, fresh)["count"] == 1


@pytest.mark.parametrize("prefix", ["\x01", "\u200b", " \t\x01"])
def test_formula_prefix(prefix):
    value = prefix + "=A1"
    raw = ("code,name\n001," + value).encode()
    assert imports.parse(raw, "csv", "products")[1] == [
        imports.issue(2, "name", "INVALID_CELL")
    ]
    assert reports.safe(value) == "'" + value


@pytest.mark.parametrize("fmt", ["csv", "xlsx"])
def test_row_limit(fmt):
    def document(count):
        if fmt == "csv":
            return b"code,name\n" + b"a,b\n" * count
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("xl/workbook.xml", "<workbook><sheet/></workbook>")
            xml = [
                '<row r="1"><c r="A1"><v>code</v></c><c r="B1"><v>name</v></c></row>'
            ]
            xml.extend(
                f'<row r="{n}"><c r="A{n}"><v>a</v></c><c r="B{n}"><v>b</v></c></row>'
                for n in range(2, count + 2)
            )
            z.writestr(
                "xl/worksheets/sheet1.xml",
                "<worksheet><sheetData>" + "".join(xml) + "</sheetData></worksheet>",
            )
        return out.getvalue()

    valid, issues = imports.parse(document(10000), fmt, "products")
    assert len(valid) == 10000 and not issues
    assert imports.parse(document(10001), fmt, "products")[1] == [
        imports.issue(10002, "", "LIMIT")
    ]


def test_english_showcase(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    with owner.begin() as c:
        c.execute(text("insert into demo_marker values(true)"))
    args = ["seed-demo", "--directory", str(tmp_path), "--lang", "en"]
    cli.main(args)
    path = tmp_path / "demo-credentials.txt"
    credentials = path.read_bytes()
    cli.main(args)
    assert path.read_bytes() == credentials
    admins = set()
    for line in credentials.decode().splitlines():
        slug, user, password = line.split()
        if user != "admin":
            continue
        admins.add(slug)
        client = browser()
        assert login(client, slug, user, password).is_success
        data = get(client, "/factory")
        assert len(data["orders"]) == 6
        for kind in ("products", "stations", "customers"):
            assert all(item["name"].startswith("Demo ") for item in data[kind])
        orders = {o["order_no"]: o for o in data["orders"]}
        assert orders["WO-002"]["status"] == "cancelled"
        returned = orders["WO-004"]
        assert returned["status"] == "returned"
        detail = get(client, "/orders/" + returned["id"])
        assert len(detail["inspections"]) == 3
        aoi = [i for i in detail["inspections"] if i["source"] == "aoi"]
        assert len(aoi) == 1 and aoi[0]["result"] == "NG"
        assert detail["events"][-1]["reason"] == "Polish surface scratch"
    assert admins == {"demo", "demo-b"}
    with pytest.raises(RuntimeError, match="credentials unavailable"):
        cli.main(["seed-demo", "--directory", str(tmp_path / "other"), "--lang", "en"])


def test_english_seed_rolls_back_on_replay_mismatch(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    with owner.begin() as c:
        c.execute(text("insert into demo_marker values(true)"))
    original = demo.record

    def inconsistent_receipt(*args, **kwargs):
        result = original(*args, **kwargs)
        return {"id": uuid4()} if "kid" in kwargs else result

    monkeypatch.setattr(demo, "record", inconsistent_receipt)
    with pytest.raises(RuntimeError, match="AOI replay"):
        cli.main(["seed-demo", "--directory", str(tmp_path), "--lang", "en"])
    assert not (tmp_path / "demo-credentials.txt").exists()
    with owner.connect() as c:
        assert not c.scalar(
            text("select exists(select from tenants where slug='demo')")
        )
