"""Job endpoints. Owner, role and expiry are checked on every access."""

import json
from hashlib import sha256
from typing import Literal
from uuid import UUID

from fastapi import Body, Request, Response
from sqlalchemy import text

from .factory import Manager, allow, one, require
from .imports import insert_batch, preview
from .reports import Period, export

Category = Literal["products", "stations", "customers", "orders"]


def enqueue(c, u, kind, key, params, upload=None):
    allow(u, Manager)
    # Release only the expired key. Existing links stay expired until cleanup.
    c.execute(
        text("""update jobs set dedupe='expired:'||id::text
        where tenant_id=:t and user_id=:uid and kind=:kind and dedupe=:key and expires<=now()"""),
        {"t": u.tenant_id, "uid": u.id, "kind": kind, "key": key},
    )
    result = (
        c.execute(
            text("""insert into jobs(tenant_id,user_id,kind,dedupe,input,upload)
    values(:t,:uid,:kind,:key,cast(:params as jsonb),:upload)
    on conflict(tenant_id,user_id,kind,dedupe) do update set dedupe=excluded.dedupe
    where jobs.input=excluded.input and jobs.expires>now() returning id,state"""),
            {
                "t": u.tenant_id,
                "uid": u.id,
                "kind": kind,
                "key": key,
                "params": json.dumps(params),
                "upload": upload,
            },
        )
        .mappings()
        .first()
    )
    require(result is not None)
    return result


def owned(c, u, jid, lock=False):
    allow(u, Manager)
    columns = "id,kind,state,result,input,expires" + (",upload" if lock else "")
    return one(
        c,
        f"""select {columns} from jobs where tenant_id=:t and id=:id and user_id=:uid
        and expires>clock_timestamp() {"for update" if lock else ""}""",
        t=u.tenant_id,
        uid=u.id,
        id=jid,
    )


def register(app, authorized):
    prefix = "/api/v1"

    @app.post(prefix + "/imports", status_code=202)
    def upload(
        request: Request,
        kind: Category,
        fmt: Literal["csv", "xlsx"],
        request_id: UUID | None = None,
        data: bytes = Body(media_type="application/octet-stream"),
    ):
        with authorized(request, business=True) as (c, u):
            digest = sha256(data).hexdigest()
            return enqueue(
                c,
                u,
                kind,
                str(request_id) if request_id else fmt + digest,
                {"fmt": fmt, "digest": digest},
                data,
            )

    @app.post(prefix + "/reports", status_code=202)
    def reports(request: Request, body: Period):
        require(body.start <= body.end and body.end.year < 9999, 422)
        with authorized(request, business=True) as (c, u):
            return enqueue(
                c, u, "report", str(body.request_id), body.model_dump(mode="json")
            )

    @app.get(prefix + "/jobs/{jid}")
    def status(request: Request, jid: UUID):
        with authorized(request, business=True) as (c, u):
            return owned(c, u, jid)

    @app.post(prefix + "/jobs/{jid}/confirm")
    def confirm(request: Request, jid: UUID):
        with authorized(request, business=True) as (c, u):
            job = owned(c, u, jid, True)
            require(
                job["kind"] != "report"
                and job["state"] == "ready"
                and not job["result"]["issues"]
            )
            data = job["upload"]
            require(sha256(data).hexdigest() == job["input"]["digest"])
            records, issues = preview(
                c, u.tenant_id, data, job["input"]["fmt"], job["kind"]
            )
            require(not issues)
            insert_batch(c, u, job["kind"], records)
            c.execute(
                text(
                    "update jobs set state='confirmed',upload=null where tenant_id=:t and id=:id"
                ),
                {"t": u.tenant_id, "id": jid},
            )
            return {"count": len(records)}

    @app.get(prefix + "/jobs/{jid}/csv/{section}")
    def download(
        request: Request,
        jid: UUID,
        section: Literal["summary", "trend", "products", "stations", "details"],
        lang: Literal["zh", "en"] = "zh",
    ):
        with authorized(request, business=True) as (c, u):
            job = owned(c, u, jid)
            require(job["kind"] == "report" and job["state"] == "ready")
            return Response(
                export(job["result"][section], lang),
                media_type="text/csv",
                headers={
                    "Content-Disposition": f'attachment; filename="{section}.csv"'
                },
            )
