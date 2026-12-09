"""Run Claude's six M3 mutations separately against disposable backend copies."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

CASES = [
    (
        "R1",
        "reports",
        " and status!='cancelled'",
        "",
        "test_report",
        'summary["eligible"]',
    ),
    (
        "M3",
        "imports",
        "budget -= len(raw)\n            check(budget >= 0)",
        "pass",
        "test_expansion_budget",
        "INVALID_FILE",
    ),
    (
        "R5",
        "reports",
        "at time zone timezone as lo",
        "at time zone 'UTC' as lo",
        "test_report",
        "first_day",
    ),
    (
        "R8",
        "reports",
        '0 if key == "day" else -x["ng"]',
        "0",
        "test_defect_ranking",
        "expected",
    ),
    ("M2", "imports", '"<!" not in xml and ', "", "test_dtd_rejected", '["issues"]'),
    (
        "W3",
        "worker",
        "and available>clock_timestamp() ",
        "",
        "test_leases",
        "not worker.process",
    ),
]


def main():
    backend = Path(__file__).resolve().parents[1] / "backend"
    if os.environ.get("APP_ENV") != "test":
        raise SystemExit("Load the dedicated test environment first")
    for case, module, old, new, test, assertion in CASES:
        with TemporaryDirectory(prefix="m3-review-") as tmp:
            root = Path(tmp)
            for directory in ("src", "tests"):
                shutil.copytree(
                    backend / directory,
                    root / directory,
                    ignore=shutil.ignore_patterns("__pycache__"),
                )
            shutil.copyfile(backend / "pyproject.toml", root / "pyproject.toml")
            file = root / "src/yolab_workorder" / (module + ".py")
            source = file.read_text(encoding="utf-8")
            if source.count(old) != 1:
                raise SystemExit(f"{case}: mutation no longer matches")
            file.write_text(source.replace(old, new), encoding="utf-8")
            node = f"tests/test_data.py::{test}"
            proc = subprocess.run(
                [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", node],
                cwd=root,
                capture_output=True,
                text=True,
            )
            output = proc.stdout.replace("\\", "/")
            if (
                proc.returncode != 1
                or "FAILED " + node not in output
                or assertion not in output
                or "AssertionError" not in output
                and "E   assert" not in output
            ):
                raise SystemExit(proc.stdout + proc.stderr)
            print(case, test, "caught", flush=True)


if __name__ == "__main__":
    main()
