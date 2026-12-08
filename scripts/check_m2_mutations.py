"""Reproduce the M2 review mutations on a disposable copy, never the checkout."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

backend = Path(__file__).resolve().parents[1] / "backend"
if os.environ.get("APP_ENV") != "test":
    raise SystemExit("Load the test environment first")


def check(root, case, test, runs, expected):
    for n in range(runs):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "pytest",
                "-q",
                "--tb=short",
                "tests/test_factory.py",
                "-k",
                test,
            ],
            cwd=root,
            capture_output=True,
            text=True,
        )
        if (
            result.returncode != 1
            or expected not in result.stdout
            or "FAILED tests/test_factory.py::test_" + test
            not in result.stdout.replace("\\", "/")
        ):
            raise SystemExit(result.stdout + result.stderr)
        print(case, n + 1, "detected", expected, flush=True)


with TemporaryDirectory(prefix="m2-review-") as tmp:
    root = Path(tmp)
    for folder in ("src", "tests", "alembic"):
        shutil.copytree(
            backend / folder,
            root / folder,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    for file in ("pyproject.toml", "alembic.ini"):
        shutil.copyfile(backend / file, root / file)
    factory = root / "src/yolab_workorder/factory.py"
    original = factory.read_text(encoding="utf8")
    start = original.index("    c.execute(", original.index("def record("))
    end = original.index("    existing = rows(", start)
    for case, test, runs, old, new, expected in (
        (
            "X1",
            "cancel_permissions",
            1,
            'if a in ("start", "submit")',
            'if a in ("start", "submit", "cancel")',
            "assert 200 == 403",
        ),
        (
            "L2",
            "locked_version",
            3,
            "{visible(u)} for update",
            "{visible(u)}",
            "assert 200 == 409",
        ),
        ("L3", "locked_replay", 3, original[start:end], "", "assert 409 == 200"),
    ):
        assert original.count(old) == 1
        factory.write_text(original.replace(old, new), encoding="utf8")
        check(root, case, test, runs, expected)
