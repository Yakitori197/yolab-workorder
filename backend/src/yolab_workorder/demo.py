"""Synthetic records created inside the guarded seed-demo transaction."""

from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import text

from .factory import Command, Reading, advance, event, kinds, one, record, rows


def populate(c, t, slug):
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
                record(
                    c,
                    t,
                    Reading(
                        order_no=order["order_no"],
                        round=1,
                        event_id=uuid4().hex,
                        result="NG" if defect else "OK",
                        defect_code="scratch" if defect else None,
                    ),
                    uid=users["inspector"],
                )
            if bad:
                returned = move(order, "return", reason="表面刮痕")
                if n == 2:
                    move(returned, "cancel", reason="試製結束")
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
