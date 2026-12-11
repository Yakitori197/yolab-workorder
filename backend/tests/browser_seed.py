"""Create an isolated company for the English browser test only."""

import os
from uuid import uuid4

from sqlalchemy import create_engine, text

from yolab_workorder.cli import demo_company


def main():
    if os.environ["APP_ENV"] != "test":
        raise RuntimeError("Test environment required")
    engine = create_engine(os.environ["MIGRATION_URL"], hide_parameters=True)
    slug = "en-" + uuid4().hex
    with engine.begin() as connection:
        if (
            connection.scalar(text("select current_database()"))
            != "yolab_workorder_test"
        ):
            raise RuntimeError("Dedicated test database required")
        accounts = demo_company(connection, slug, "Demo Lumen Works", "en")
    print(slug, accounts["admin"])


if __name__ == "__main__":
    main()
