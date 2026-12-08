"""Windows verification entrypoint, including Windows PowerShell 5.1."""

import os
import re
import subprocess
import sys
from hashlib import file_digest
from pathlib import Path
from tempfile import mkdtemp

root = Path(__file__).resolve().parents[1]
tools = Path("D:/tools/yolab-workorder")
backend = root / "backend"
env = os.environ.copy()
for key in (
    "MIGRATION_URL",
    "DATABASE_URL",
    "PYTHONPATH",
    "DEMO_MODE",
    "WEB_ORIGIN",
    "METRICS_TOKEN",
    "TRUSTED_PROXIES",
):
    env.pop(key, None)
env.update(
    TEMP=str(tools / "tmp"),
    TMP=str(tools / "tmp"),
    PIP_CACHE_DIR=str(tools / "pip"),
    PIP_DISABLE_PIP_VERSION_CHECK="1",
    npm_config_cache=str(tools / "npm"),
)
node = Path("C:/Program Files/nodejs")
env["PATH"] = os.pathsep.join(
    [str(root / ".venv/Scripts"), str(node), "D:/tools/pgsql/bin", env["PATH"]]
)


def run(*args, cwd=backend, settings=env):
    print("+", *args, flush=True)
    subprocess.run(args, check=True, cwd=cwd, env=settings)


def venv(path, lock):
    run(sys.executable, "-m", "venv", path)
    exe = path / "Scripts/python.exe"
    run(
        exe,
        "-m",
        "pip",
        "install",
        "-q",
        "--no-compile",
        "--require-hashes",
        "-r",
        lock,
    )
    # Native SQLAlchemy extensions are unavailable under local application control.
    hashes = (backend / lock).read_text(encoding="utf8")
    match = re.search(r"^sqlalchemy==([\d.]+) ", hashes, re.MULTILINE)
    if not match:
        raise ValueError("SQLAlchemy not pinned")
    version = match[1]
    run(
        exe,
        "-m",
        "pip",
        "download",
        "-q",
        "--no-deps",
        "--only-binary=:all:",
        "--platform",
        "any",
        f"sqlalchemy=={version}",
        "-d",
        path,
    )
    wheel = path / f"sqlalchemy-{version}-py3-none-any.whl"
    with wheel.open("rb") as stream:
        if "sha256:" + file_digest(stream, "sha256").hexdigest() not in hashes:
            raise ValueError("Wheel hash mismatch")
    run(exe, "-m", "pip", "install", "--force-reinstall", "--no-deps", "-q", wheel)
    run(exe, "-m", "pip", "check")
    return exe


def database():
    settings = env.copy()
    settings["APP_ENV"] = "test"
    for role, key in (("wo_app", "DATABASE_URL"), ("wo_owner", "MIGRATION_URL")):
        password = (tools / f"{role}.pw").read_text(encoding="ascii").strip()
        settings[key] = (
            f"postgresql+psycopg://{role}:{password}@127.0.0.1:5432/yolab_workorder_test"
        )
    return settings


def main():
    if sys.argv[1:] == ["--browser"]:
        settings = database()
        settings["PYTHONPATH"] = str(backend / "src")
        run(node / "node.exe", "../frontend/e2e/identity.mjs", settings=settings)
        return
    if sys.argv[1:] != ["--reset-test-db"]:
        raise SystemExit("Use --reset-test-db to clear yolab_workorder_test only")
    run(sys.executable, "scripts/check_shell.py", cwd=root)
    py = venv(root / ".venv", "requirements-dev.lock")
    for lock in ("requirements.lock", "requirements-dev.lock"):
        run(py, "-m", "pip_audit", "--require-hashes", "--disable-pip", "-r", lock)
    for args in ("ruff check .", "ruff format --check .", "pyright"):
        run(py, "-m", *args.split())
    settings = database()
    for args in (
        "downgrade base",
        "upgrade head",
        "downgrade -1",
        "upgrade head",
        "current",
    ):
        run(py, "-m", "alembic", *args.split(), settings=settings)
    run(
        py,
        "-m",
        "pytest",
        "-q",
        "--cov",
        "--cov-report=json:coverage.json",
        settings=settings,
    )
    run(py, "check_coverage.py")
    out = Path(mkdtemp(dir=tools / "tmp", prefix="verify-"))
    run(py, "-m", "build", "--wheel", "--no-isolation", "--outdir", out)
    smoke = venv(out / "clean", "requirements.lock")
    (wheel,) = out.glob("*.whl")
    run(smoke, "-m", "pip", "install", "--no-deps", wheel)
    run(smoke, "-m", "pip", "check")
    settings.pop("MIGRATION_URL")
    run(smoke, root / "scripts/smoke_ready.py", cwd=out, settings=settings)
    for args in (
        "ci",
        "audit --audit-level=low",
        "run lint",
        "run typecheck",
        "run coverage",
        "run build",
    ):
        run(node / "npm.cmd", *args.split(), cwd=root / "frontend")
    print("Verification completed")


if __name__ == "__main__":
    main()
