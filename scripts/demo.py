"""Start a local Windows portfolio demo. Run from a D-drive checkout."""

import argparse
import contextlib
import json
import msvcrt
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import verify

ROOT = verify.root
PG = Path("D:/tools/pgsql/bin")
PORT = 55432
DB = "yolab_workorder_demo"
URL = "http://127.0.0.1:5173"


def private_directory(showcase, lang):
    identity = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"])
    match = re.search(rb"S-1-[0-9-]+", identity)
    if not match:
        raise SystemExit("Cannot identify the current Windows user")
    sid = match[0].decode("ascii")
    prefix = "demo-showcase-" if showcase else "demo-"
    if lang == "en":
        prefix += "en-"
    state = verify.tools / (prefix + sid)
    if state.resolve().is_relative_to(ROOT.resolve()):
        raise SystemExit("Demo state must be outside the checkout")
    state.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "icacls",
            str(state),
            "/inheritance:r",
            "/grant:r",
            f"*{sid}:(OI)(CI)F",
            "*S-1-5-18:(OI)(CI)F",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    return state


def free_port(port):
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            raise SystemExit(
                f"Port {port} is in use. Close its application and retry."
            ) from None


def credentials(state):
    path = state / "database.json"
    if not path.exists():
        if (state / "pgdata").exists():
            raise SystemExit("Existing cluster is missing its credentials")
        with path.open("x", encoding="utf-8") as stream:
            json.dump(
                {
                    role: secrets.token_urlsafe(32)
                    for role in ("postgres", "wo_owner", "wo_app")
                },
                stream,
            )
    return json.loads(path.read_text(encoding="utf-8"))


def sql(env, password, statement, database="postgres", user="postgres"):
    proc = subprocess.run(
        [
            PG / "psql.exe",
            "-X",
            "-qAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-h",
            "127.0.0.1",
            "-p",
            str(PORT),
            "-U",
            user,
            "-d",
            database,
        ],
        check=False,
        input=statement,
        text=True,
        capture_output=True,
        env={**env, "PGPASSWORD": password},
    )
    if proc.returncode:
        # psql errors can include parts of the SQL statement.
        raise RuntimeError(
            f"Local Demo database setup failed (psql exit {proc.returncode})"
        )
    return proc.stdout.strip()


@contextlib.contextmanager
def cluster(state, env, password):
    data = state / "pgdata"
    ctl = [PG / "pg_ctl.exe", "-D", data, "-w", "-t", "180"]
    if not (data / "PG_VERSION").is_file():
        pwfile = state / "init-password.tmp"
        try:
            pwfile.write_text(password + "\n", encoding="ascii")
            verify.run(
                PG / "initdb.exe",
                "-D",
                data,
                "-U",
                "postgres",
                "--pwfile",
                pwfile,
                "--auth=scram-sha-256",
                "--encoding=UTF8",
                "--locale=C",
                settings=env,
            )
        finally:
            pwfile.unlink(missing_ok=True)
    verify.run(
        *ctl,
        "-l",
        state / "postgres.log",
        "-o",
        f"-h 127.0.0.1 -p {PORT}",
        "start",
        settings=env,
    )
    try:
        yield
    finally:
        verify.run(*ctl, "-m", "fast", "stop", settings=env)


def prepare_database(env, passwords, py, state, lang):
    admin = passwords["postgres"]
    for role in ("wo_owner", "wo_app"):
        if not sql(env, admin, f"SELECT 1 FROM pg_roles WHERE rolname='{role}'"):
            # psql reads the password from its environment, never from argv.
            sql(
                {**env, "NEW_ROLE_PW": passwords[role]},
                admin,
                f"\\getenv pw NEW_ROLE_PW\nCREATE ROLE {role} LOGIN NOBYPASSRLS PASSWORD :'pw';",
            )
    existing = sql(env, admin, f"SELECT 1 FROM pg_database WHERE datname='{DB}'")
    if not existing:
        sql(env, admin, f"CREATE DATABASE {DB} OWNER wo_owner")
        sql(env, admin, f"COMMENT ON DATABASE {DB} IS 'yolab-demo-initializing'")
    marker = sql(
        env,
        admin,
        f"SELECT shobj_description(oid,'pg_database') FROM pg_database WHERE datname='{DB}'",
    )
    if marker not in ("yolab-demo-initializing", "yolab-demo-ready"):
        raise SystemExit("Refusing to seed an unrecognized database")

    def dsn(role):
        return f"postgresql+psycopg://{role}:{passwords[role]}@127.0.0.1:{PORT}/{DB}"

    owner_env = {**env, "MIGRATION_URL": dsn("wo_owner")}
    verify.run(py, "-m", "alembic", "upgrade", "head", settings=owner_env)
    if marker == "yolab-demo-initializing":
        sql(
            env,
            passwords["wo_owner"],
            "INSERT INTO demo_marker VALUES(true) ON CONFLICT DO NOTHING",
            DB,
            "wo_owner",
        )
        sql(env, admin, f"COMMENT ON DATABASE {DB} IS 'yolab-demo-ready'")
    verify.run(
        py,
        "-m",
        "yolab_workorder.cli",
        "seed-demo",
        "--directory",
        state,
        "--lang",
        lang,
        settings=owner_env,
    )
    return {**env, "DATABASE_URL": dsn("wo_app")}


def stop_tree(process):
    if process.poll() is None:
        subprocess.run(
            ["taskkill", "/pid", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            check=False,
        )
    process.wait(timeout=15)


def serve(py, env, app_env, state, lang):
    commands = [
        ([py, "-m", "yolab_workorder.server"], verify.backend, app_env),
        ([py, "-m", "yolab_workorder.worker"], verify.backend, app_env),
        (
            [verify.node / "node.exe", "node_modules/vite/bin/vite.js"],
            ROOT / "frontend",
            env,
        ),
    ]
    with contextlib.ExitStack() as cleanup:
        children = []
        for command, cwd, settings in commands:
            child = subprocess.Popen(
                command,
                cwd=cwd,
                env=settings,
                stdin=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
            )
            cleanup.callback(stop_tree, child)
            children.append(child)

        def check_children():
            if any(child.poll() is not None for child in children):
                raise RuntimeError("A Demo process exited. See the preceding log.")

        for endpoint in ("http://127.0.0.1:8000/ready", URL):
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                check_children()
                try:
                    with urlopen(endpoint, timeout=2) as response:
                        if response.status == 200:
                            break
                except (OSError, URLError):
                    pass
                time.sleep(0.25)
            else:
                raise RuntimeError("Demo readiness timed out: " + endpoint)
        address = URL + "/?lang=en" if lang == "en" else URL
        print(
            f"\nDemo ready: {address}\nCompanies: demo / demo-b\nAccounts: {state / 'demo-credentials.txt'}\nPress Enter to stop.",
            flush=True,
        )
        stop = threading.Event()

        def read_line():
            sys.stdin.readline()
            stop.set()

        threading.Thread(target=read_line, daemon=True).start()
        while not stop.wait(1):
            check_children()


def main():
    if os.getenv("APP_ENV", "demo") not in {"development", "test", "demo"}:
        raise SystemExit("Demo forbidden in production")
    if ROOT.drive.upper() != "D:":
        raise SystemExit("Clone the project on D: before running the Demo")
    for exe in (PG / "pg_ctl.exe", verify.node / "npm.cmd"):
        if not exe.is_file():
            raise SystemExit(f"Missing prerequisite: {exe}")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--showcase", action="store_true", help="Use a separate showcase data directory"
    )
    parser.add_argument("--lang", choices=("zh", "en"), default="zh")
    args = parser.parse_args()
    lang = args.lang
    state = private_directory(args.showcase, lang)
    with (state / "launcher.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise SystemExit("Another Demo launcher is running") from None
        for port in (8000, 5173, PORT):
            free_port(port)
        (verify.tools / "tmp").mkdir(parents=True, exist_ok=True)
        env = {
            **verify.env,
            "APP_ENV": "demo",
            "DEMO_MODE": "1",
            "PSYCOPG_IMPL": "python",
            "PYTHONPATH": str(verify.backend / "src"),
            "PATH": str(PG) + os.pathsep + verify.env["PATH"],
        }
        py = verify.venv(ROOT / ".venv-demo", "requirements.lock")
        verify.run(verify.node / "npm.cmd", "ci", cwd=ROOT / "frontend", settings=env)
        passwords = credentials(state)
        with cluster(state, env, passwords["postgres"]):
            app_env = prepare_database(env, passwords, py, state, lang)
            serve(py, env, app_env, state, lang)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
