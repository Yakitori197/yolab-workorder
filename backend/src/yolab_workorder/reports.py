"""All metrics derive from one PostgreSQL statement snapshot."""

import csv
import io
from datetime import date
from uuid import UUID

from .cells import formula_prefix
from .factory import one
from .identity import Form


class Period(Form):
    start: date
    end: date
    product_id: UUID | None = None
    station_id: UUID | None = None
    request_id: UUID


def ratio(n, d):
    return round(n * 100 / d, 2) if d else None


def group(details, key):
    totals = {}
    for row in details:
        value = row[key]
        bucket = totals.setdefault(value, {"label": value, "samples": 0, "ng": 0})
        bucket["samples"] += 1
        bucket["ng"] += int(row["result"] == "NG")
    for bucket in totals.values():
        n, bad = bucket["samples"], bucket["ng"]
        bucket.update(yield_pct=ratio(n - bad, n), defect_pct=ratio(bad, n))
    return sorted(
        totals.values(), key=lambda x: (0 if key == "day" else -x["ng"], x["label"])
    )


def report(c, t, params):
    data = one(
        c,
        """
    with bounds as (
      select timezone as zone,statement_timestamp() as as_of,
      cast(:start as date)::timestamp at time zone timezone as lo,
      (cast(:end as date)+1)::timestamp at time zone timezone as hi
      from tenants where id=:t
    ), selected as not materialized (
      select o.* from work_orders o where o.tenant_id=:t
      and (cast(:product_id as uuid) is null or o.product_id=cast(:product_id as uuid))
      and (cast(:station_id as uuid) is null or o.station_id=cast(:station_id as uuid))
    ), due as (
      select count(*) as eligible,count(*) filter(where completed_at<=due_at) as on_time
      from selected,bounds where due_at>=lo and due_at<hi and status!='cancelled'
      and (due_at<=as_of or completed_at is not null)
    ), samples as (
      select (i.inspected_at at time zone zone)::date as day,i.inspected_at,o.id as order_id,o.order_no,o.status,
        p.code as product,s.code as station,i.round,i.source,i.result,i.defect_code
      from inspections i join selected o on o.id=i.order_id
      join products p on p.tenant_id=:t and p.id=o.product_id
      join stations s on s.tenant_id=:t and s.id=o.station_id cross join bounds
      where i.tenant_id=:t and i.inspected_at>=lo and i.inspected_at<hi
      order by i.inspected_at,i.id
    ) select zone,as_of,eligible,on_time,coalesce((select jsonb_agg(samples) from samples),'[]'::jsonb) as details
    from bounds,due""",
        t=t,
        **params,
    )
    details = data["details"]
    good = sum(x["result"] == "OK" for x in details)
    summary = {
        "zone": data["zone"],
        "as_of": data["as_of"].isoformat(),
        "start": params["start"],
        "end": params["end"],
        "samples": len(details),
        "passed": good,
        "yield_pct": ratio(good, len(details)),
        "eligible": data["eligible"],
        "on_time": data["on_time"],
        "on_time_pct": ratio(data["on_time"], data["eligible"]),
    }
    return {
        "summary": [summary],
        "trend": group(details, "day"),
        "products": group(details, "product"),
        "stations": group(details, "station"),
        "details": details,
    }


def safe(value):
    return "'" + value if isinstance(value, str) and formula_prefix(value) else value


EN_HEADERS = {
    "zone": "Time zone",
    "as_of": "Snapshot time",
    "yield_pct": "Yield (%)",
    "on_time": "Orders on time",
    "eligible": "Eligible orders",
    "on_time_pct": "On-time delivery (%)",
    "defect_pct": "Defect rate (%)",
    "ng": "NG",
    "order_id": "Order ID",
    "order_no": "Order number",
}


def export(records, lang="zh"):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    if records:
        fields = list(records[0])
        # PostgreSQL JSONB does not preserve the summary's original key order.
        if "start" in fields and "end" in fields:
            fields.remove("start")
            fields.insert(fields.index("end"), "start")
        if lang == "en":
            writer.writerow(
                EN_HEADERS.get(k, k.replace("_", " ").capitalize()) for k in fields
            )
        else:
            writer.writerow(fields)
        for row in records:
            writer.writerow(safe(row[k]) for k in fields)
    return stream.getvalue().encode("utf-8-sig")
