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
    for n in range(1, 7):
        links = {}
        for table, column in kinds.items():
            label = {
                "products": "精密環",
                "stations": "外觀站",
                "customers": "星禾樣品社",
            }[table]
            code = f"{table[0].upper()}-{1 + n % 2:03}"
            links[column] = c.scalar(
                text(f"""insert into {table}(tenant_id,code,name) values(:t,:code,:name)
            on conflict(tenant_id,code) do update set name=excluded.name returning id"""),
                {"t": t, "code": code, "name": f"{slug} {label} {code}"},
            )
        order = one(
            c,
            """insert into work_orders(tenant_id,order_no,product_id,station_id,customer_id,quantity,due_at)
          values(:t,:no,:product_id,:station_id,:customer_id,:qty,now()+:days*interval '1 day') returning *""",
            t=t,
            no=f"WO-{n:03}",
            qty=n * 20,
            days=n - 2,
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
        if n == 6:
            continue
        order = move(move(order, "start"), "submit")
        if n == 5:
            continue
        bad = n in (2, 4)
        record(
            c,
            t,
            Reading(
                order_no=order["order_no"],
                round=1,
                event_id=uuid4().hex,
                result="NG" if bad else "OK",
                defect_code="scratch" if bad else None,
            ),
            uid=users["inspector"],
        )
        if bad:
            returned = move(order, "return", reason="表面刮痕")
            if n == 2:
                move(returned, "cancel", reason="試製結束")
        else:
            move(order, "complete")
