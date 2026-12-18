"""make load: 3 headless locust runs against local uvicorn on a copy of the database.

Before each run the copy is recreated from the seed-load database (TEMPLATE), so all
runs start from the same data. CPU and RSS of the server process are sampled once a
second with psutil.
"""

import asyncio
import csv
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import psutil
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_database_url

LOCAL_HOSTS = {"localhost", "127.0.0.1"}
LOAD_DATABASE = "expense_tracker_load"
# PERF_DIR keeps earlier results, e.g. PERF_DIR=docs/perf/after make load.
PERF_DIR = Path(os.environ.get("PERF_DIR", "docs/perf"))
RAW_DIR = PERF_DIR / "raw"
LOCUSTFILE = "tests/load/locustfile.py"
PORT = 8765
HOST = f"http://127.0.0.1:{PORT}"
RUNS = 3
USERS = 20
SPAWN_RATE = 20
DURATION_SECONDS = 60
STARTUP_TIMEOUT_SECONDS = 15


async def recreate_copy(source_url: str) -> str:
    url = make_url(source_url)
    if url.host not in LOCAL_HOSTS:
        raise SystemExit(f"make load is for a local database only, got {url.host!r}")
    engine = create_async_engine(
        url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    try:
        async with engine.connect() as connection:
            await connection.execute(
                text(f'DROP DATABASE IF EXISTS "{LOAD_DATABASE}" WITH (FORCE)')
            )
            await connection.execute(
                text(f'CREATE DATABASE "{LOAD_DATABASE}" TEMPLATE "{url.database}"')
            )
    finally:
        await engine.dispose()
    return url.set(database=LOAD_DATABASE).render_as_string(hide_password=False)


def get_json(path: str) -> dict[str, str]:
    with urllib.request.urlopen(f"{HOST}{path}", timeout=2) as response:
        result: dict[str, str] = json.loads(response.read())
        return result


def wait_ready(process: subprocess.Popen[bytes]) -> None:
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise SystemExit("uvicorn exited before /ready")
        try:
            get_json("/ready")
            return
        except OSError:
            time.sleep(0.2)
    raise SystemExit("uvicorn did not become ready")


class Sampler(threading.Thread):
    """CPU % (100 = one core) and RSS of the server process, once a second."""

    def __init__(self, pid: int) -> None:
        super().__init__(daemon=True)
        self.process = psutil.Process(pid)
        self.rows: list[tuple[int, float, float]] = []
        self.stopped = threading.Event()

    def run(self) -> None:
        self.process.cpu_percent(None)
        second = 0
        while not self.stopped.wait(1):
            second += 1
            cpu = self.process.cpu_percent(None)
            rss_mb = self.process.memory_info().rss / 2**20
            self.rows.append((second, cpu, round(rss_mb, 1)))


def cpu_seconds(process: psutil.Process) -> float:
    times = process.cpu_times()
    return float(times.user + times.system)


UVICORN_COMMAND = [
    sys.executable,
    "-m",
    "uvicorn",
    "app.main:app",
    "--host",
    "127.0.0.1",
    "--port",
    str(PORT),
]


def run_once(
    label: str,
    database_url: str,
    sha: str,
    server_command: list[str] = UVICORN_COMMAND,
    server_env: dict[str, str] | None = None,
) -> dict[str, object]:
    """One locust run; files go to RAW_DIR with the label as prefix."""
    env = {
        **os.environ,
        **(server_env or {}),
        "DATABASE_URL": database_url,
        "GIT_SHA": sha,
    }
    server = subprocess.Popen(
        server_command,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        wait_ready(server)
        version = get_json("/version")
        process = psutil.Process(server.pid)
        sampler = Sampler(server.pid)
        cpu_before = cpu_seconds(process)
        started = time.monotonic()
        sampler.start()
        subprocess.run(
            [
                sys.executable,
                "-m",
                "locust",
                "-f",
                LOCUSTFILE,
                "--headless",
                "--only-summary",
                "-u",
                str(USERS),
                "-r",
                str(SPAWN_RATE),
                "-t",
                f"{DURATION_SECONDS}s",
                "--host",
                HOST,
                "--csv",
                str(RAW_DIR / label),
            ],
            env={**os.environ, "PYTHONPATH": "."},
            check=False,
        )
        wall = time.monotonic() - started
        cpu = cpu_seconds(process) - cpu_before
        sampler.stopped.set()
        sampler.join()
    finally:
        server.terminate()
        server.wait()
    with (RAW_DIR / f"{label}_resources.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["second", "cpu_percent", "rss_mb"])
        writer.writerows(sampler.rows)
    return {
        "run": label,
        "version": version,
        "wall_seconds": round(wall, 2),
        "server_cpu_seconds": round(cpu, 2),
    }


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    runs = []
    for number in range(1, RUNS + 1):
        database_url = asyncio.run(recreate_copy(get_database_url()))
        print(f"load run {number}/{RUNS}")
        runs.append(run_once(f"run{number}", database_url, sha))
    params = {
        "locustfile": LOCUSTFILE,
        "users": USERS,
        "spawn_rate": SPAWN_RATE,
        "duration_seconds": DURATION_SECONDS,
        "host": HOST,
        "database": LOAD_DATABASE,
        "runs": runs,
    }
    (RAW_DIR / "params.json").write_text(json.dumps(params, indent=2) + "\n")
    print(json.dumps(params, indent=2))


if __name__ == "__main__":
    main()
