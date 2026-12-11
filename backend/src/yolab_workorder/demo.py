"""Synthetic records created inside the guarded seed-demo transaction."""

from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import text

from .factory import (
    Command,
    MachineReading,
    Reading,
    advance,
    event,
    kinds,
    one,
    record,
    rows,
)


def replay_defect(c, tenant, order, admin_id):
    # The synthetic device only needs a historical identity, never a usable key.
    key_id = c.scalar(
        text("""insert into api_keys(tenant_id,prefix,digest,slot,created_by,revoked_at)
        values(:t,:prefix,'disabled','current',:admin,now()) returning id"""),
        {"t": tenant, "prefix": uuid4().hex, "admin": admin_id},
    )
    reading = MachineReading(
        order_no=order["order_no"],
        round=order["round"],
        event_id=uuid4().hex,
        result="NG",
        defect_code="surface-scratch",
        inspected_at=c.scalar(text("select clock_timestamp()")),
    )
    receipt = record(c, tenant, reading, kid=key_id)
    if record(c, tenant, reading, kid=key_id) != receipt:
        raise RuntimeError("AOI replay returned a different receipt")


def populate(c, t, slug, lang="zh"):
    users = {
        x["role"]: x["id"]
        for x in rows(c, "select role,id from users where tenant_id=:t", t=t)
    }
    admin = SimpleNamespace(tenant_id=t, id=users["admin"], role="admin")
    company = "星禾" if slug == "demo" else "澄月"
    masters = {
        "products": [
            ("RING-042", company + "精密定位環"),
            ("BUSH-018", company + "耐磨導套"),
        ],
        "stations": [("CNC-01", "數控車削一站"), ("QC-02", "尺寸品檢站")],
        "customers": [("KH-01", "科衡傳動工業"), ("YS-02", "遠杉自動化")],
    }
    english = lang == "en"
    if english:
        brand = "Quill" if slug == "demo-b" else "Lumen"
        masters = {
            "products": [
                ("DM-R42", f"Demo {brand} Ring"),
                ("DM-B18", f"Demo {brand} Bushing"),
            ],
            "stations": [("DM-CNC1", "Demo Turning"), ("DM-QC2", "Demo Gauge Check")],
            "customers": [("DM-F01", "Demo Finch"), ("DM-A02", "Demo Aster")],
        }
    for n, (age, due) in enumerate(
        [(9, -8), (7, -6), (5, -4), (3, -1), (1, 2), (0, 4)], start=1
    ):
        links = {}
        for table, column in kinds.items():
            code, name = masters[table][(n - 1) % 2]
            links[column] = c.scalar(
                text(f"""insert into {table}(tenant_id,code,name) values(:t,:code,:name)
            on conflict(tenant_id,code) do update set name=excluded.name returning id"""),
                {"t": t, "code": code, "name": name},
            )
        order = one(
            c,
            """insert into work_orders(tenant_id,order_no,product_id,station_id,customer_id,quantity,due_at)
          values(:t,:no,:product_id,:station_id,:customer_id,:qty,now()+:days*interval '1 day') returning *""",
            t=t,
            no=f"WO-{n:03}",
            qty=n * 20,
            days=due,
            **links,
        )
        event(c, admin, order, "create")

        def move(current, action, **extra):
            return advance(
                c,
                admin,
                current["id"],
                Command(action=action, version=current["version"], **extra),
            )

        order = move(order, "assign", assignee_id=users["operator"])
        if n < 6:
            order = move(move(order, "start"), "submit")
            bad = n in (2, 4)
            for sample in range(1 if n == 5 else 3):
                defect = bad and sample == 2
                if english and n == 4 and defect:
                    replay_defect(c, t, order, admin.id)
                    continue
                record(
                    c,
                    t,
                    Reading(
                        order_no=order["order_no"],
                        round=1,
                        event_id=uuid4().hex,
                        result="NG" if defect else "OK",
                        defect_code=("edge-burr" if english else "scratch")
                        if defect
                        else None,
                    ),
                    uid=users["inspector"],
                )
            if bad:
                reason = "Remove edge burr" if n == 2 else "Polish surface scratch"
                returned = move(
                    order, "return", reason=reason if english else "表面刮痕"
                )
                if n == 2:
                    move(
                        returned,
                        "cancel",
                        reason="Demo pilot run ended" if english else "試製結束",
                    )
            elif n < 5:
                move(order, "complete")

        # Place the synthetic shift in the past while preserving event order.
        params = {
            "t": t,
            "id": order["id"],
            "base": c.scalar(
                text("select now() - :days * interval '1 day' - interval '4 hours'"),
                {"days": age},
            ),
        }
        c.execute(
            text("""update work_orders set created_at=:base,
            submitted_at=case when submitted_at is not null then :base + interval '90 minutes' end,
            completed_at=case when completed_at is not null then :base + interval '120 minutes' end
            where tenant_id=:t and id=:id"""),
            params,
        )
        c.execute(
            text("""update order_events set at=:base + (seq-1)*interval '30 minutes'
            where tenant_id=:t and order_id=:id"""),
            params,
        )
        c.execute(
            text("""update inspections set inspected_at=:base + interval '105 minutes',
            received_at=:base + interval '106 minutes' where tenant_id=:t and order_id=:id"""),
            params,
        )
