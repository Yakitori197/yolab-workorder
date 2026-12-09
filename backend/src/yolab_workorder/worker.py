"""Run with python -m yolab_workorder.worker using only DATABASE_URL."""

import json
import logging
import os
import time

from sqlalchemy import create_engine, text

from .factory import rows
from .identity import scope
from .imports import preview
from .reports import report


def claim(engine):
    with engine.begin() as c:
        return c.execute(text("select * from claim_job()")).mappings().first()


def compute(c, t, job):
    if job["kind"] == "report":
        return report(c, t, job["input"])
    records, issues = preview(c, t, job["upload"], job["input"]["fmt"], job["kind"])
    return {
        "count": len(records),
        "issues": issues,
        "preview": [x.model_dump(mode="json") for x in records[:5]],
    }


def finish(c, lease, state, result=None):
    return c.scalar(
        text("""update jobs set state=:state,result=cast(:result as jsonb),
      available=clock_timestamp()+interval '1 second' * power(2,attempts),
      upload=case when :state='failed' then null else upload end
      where tenant_id=:company and id=:job and state='running' and attempts=:lease
      and available>clock_timestamp() and expires>clock_timestamp() returning true"""),
        {**lease, "state": state, "result": json.dumps(result)},
    )


def process(engine, lease):
    t = lease["company"]
    try:
        with engine.begin() as c:
            scope(c, t)
            jobs = rows(
                c,
                """select j.* from jobs j join users u on u.tenant_id=:company and u.id=j.user_id
              where j.tenant_id=:company and j.id=:job and j.attempts=:lease and j.state='running'
              and u.active and not u.must_change_password and u.role in ('admin','supervisor') for share of u""",
                **lease,
            )
            if not jobs:
                return finish(c, lease, "failed")
            return finish(c, lease, "ready", compute(c, t, jobs[0]))
    except Exception as error:  # noqa: BLE001 -- isolate failures to this job and retry
        logging.getLogger(__name__).warning(
            json.dumps({"job": str(lease["job"]), "error": type(error).__name__})
        )
        with engine.begin() as c:
            scope(c, t)
            return finish(c, lease, "failed" if lease["lease"] >= 3 else "queued")


def tick(engine):
    lease = claim(engine)
    if lease:
        process(engine, lease)
    return bool(lease)


def main():
    engine = create_engine(
        os.environ["DATABASE_URL"], hide_parameters=True, pool_pre_ping=True
    )
    while True:
        try:
            if tick(engine):
                continue
        except Exception as error:  # noqa: BLE001 -- recover from polling or retry transaction failures
            logging.getLogger(__name__).warning(
                "Worker poll failed (%s)", type(error).__name__
            )
        time.sleep(1)


if __name__ == "__main__":
    main()
