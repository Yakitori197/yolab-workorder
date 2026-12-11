"""Owner-only provisioning. No web endpoint can provision tenants."""

import argparse
import os
from pathlib import Path

from pydantic import TypeAdapter
from sqlalchemy import create_engine, text

from .demo import populate
from .identity import Account, Code, create_user, production


def demo_company(c, slug, name, lang):
    tenant = c.scalar(
        text("insert into tenants(slug,name) values(:slug,:name) returning id"),
        {"slug": slug, "name": name},
    )
    accounts = {
        role: create_user(c, tenant, Account(login=role, role=role), seed=True)
        for role in ("admin", "supervisor", "operator", "inspector")
    }
    populate(c, tenant, slug, lang)
    return accounts


def main(args: list[str] | None = None):
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(required=True, dest="action")
    create = commands.add_parser("create-tenant")
    create.add_argument("--slug", required=True)
    create.add_argument("--admin", required=True)
    seed = commands.add_parser("seed-demo")
    seed.add_argument("--directory", type=Path, required=True)
    seed.add_argument("--lang", choices=("zh", "en"), default="zh")
    opts = parser.parse_args(args)
    prod = production()
    engine = create_engine(os.environ["MIGRATION_URL"], hide_parameters=True)
    with engine.begin() as c:
        if opts.action == "create-tenant":
            slug = TypeAdapter(Code).validate_python(opts.slug)
            tenant = c.scalar(
                text("insert into tenants(slug,name) values(:s,:s) returning id"),
                {"s": slug},
            )
            pw = create_user(c, tenant, Account(login=opts.admin, role="admin"))
        else:
            if (
                prod
                or os.getenv("DEMO_MODE") != "1"
                or not c.scalar(text("select exists(select from demo_marker)"))
            ):
                raise RuntimeError("Demo provisioning denied")
            c.execute(text("select pg_advisory_xact_lock(61303)"))
            path = opts.directory / "demo-credentials.txt"
            if c.scalar(text("select exists(select from tenants where slug='demo')")):
                if not path.is_file():
                    raise RuntimeError("Demo credentials unavailable")
                return
            entries = []
            companies = (
                ("Demo Lumen Works", "Demo Quill Works")
                if opts.lang == "en"
                else ("星禾試製", "澄月試製")
            )
            for slug, name in zip(("demo", "demo-b"), companies, strict=True):
                accounts = demo_company(c, slug, name, opts.lang)
                for role, secret in accounts.items():
                    entries.append(f"{slug} {role} {secret}\n")
            with open(
                path, "x", encoding="utf-8", opener=lambda p, f: os.open(p, f, 0o600)
            ) as file:
                file.writelines(entries)
            return
    print(pw)


if __name__ == "__main__":
    main()
