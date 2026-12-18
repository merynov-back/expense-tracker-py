"""make profile: pyinstrument on the server for a whole make load run (60 s).

Same scenarios and parameters as make load, on a fresh copy of the seed-load database.
Writes docs/perf/profile.txt (call tree) and docs/perf/profile.md (top functions,
CPU against waiting, database time from pg_stat_database).
"""

import asyncio
import csv
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any

from pyinstrument.renderers import ConsoleRenderer
from pyinstrument.session import Session
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_database_url
from scripts.profile_server import INTERVAL_SECONDS
from scripts.run_load import (
    DURATION_SECONDS,
    LOAD_DATABASE,
    RAW_DIR,
    SPAWN_RATE,
    USERS,
    recreate_copy,
    run_once,
)

LABEL = "profile"
TREE_OUTPUT = Path("docs/perf/profile.txt")
REPORT_OUTPUT = Path("docs/perf/profile.md")
TOP = 15

FrameKey = tuple[str, str, int]

# Candidates for the bottleneck: (title, function, file, endpoints that call it).
CANDIDATES = [
    (
        "idempotency claim",
        "claim",
        "app/core/idempotency.py",
        {"POST /expenses"},
    ),
    (
        "idempotency save",
        "save",
        "app/core/idempotency.py",
        {"POST /expenses"},
    ),
    (
        "authenticate (окрема транзакція)",
        "authenticate",
        "app/users/service.py",
        {"GET /expenses/summary", "POST /expenses", "PATCH /expenses/{id}"},
    ),
]


def aggregate(root: Any) -> tuple[dict[FrameKey, float], dict[FrameKey, float]]:
    """Total time per function (each call stack counted once) and self time."""
    total: dict[FrameKey, float] = defaultdict(float)
    own: dict[FrameKey, float] = defaultdict(float)

    def walk(frame: Any, path: set[FrameKey]) -> None:
        if frame.is_synthetic:
            return
        key = (frame.function, frame.file_path_short or "", frame.line_no or 0)
        if key not in path:
            total[key] += frame.time
        own[key] += frame.total_self_time
        for child in frame.children:
            walk(child, path | {key})

    walk(root, set())
    return total, own


def select_time(root: Any) -> float:
    """Time in the selector, outermost frames only: the event loop blocks there
    when no callback is ready, i.e. waits for sockets."""

    def walk(frame: Any) -> float:
        if frame.is_synthetic:
            return 0.0
        file_path = frame.file_path_short or ""
        if frame.function.endswith("select") and file_path.endswith("selectors.py"):
            return float(frame.time)
        return sum(walk(child) for child in frame.children)

    return walk(root)


async def database_stats(url: str) -> dict[str, float]:
    engine = create_async_engine(url)
    try:
        async with engine.connect() as connection:
            row = (
                await connection.execute(
                    text(
                        "SELECT active_time, xact_commit, xact_rollback "
                        "FROM pg_stat_database WHERE datname = :name"
                    ),
                    {"name": LOAD_DATABASE},
                )
            ).one()
    finally:
        await engine.dispose()
    return {
        "active_ms": float(row[0]),
        "commits": float(row[1]),
        "rollbacks": float(row[2]),
    }


def load_stats() -> list[dict[str, str]]:
    with (RAW_DIR / f"{LABEL}_stats.csv").open() as file:
        return list(csv.DictReader(file))


def row(key: FrameKey, seconds: float, base: float) -> str:
    function, file_path, line = key
    return f"| `{function}` | `{file_path}:{line}` | {seconds:.2f} | {seconds / base:.1%} |"


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    database_url = asyncio.run(recreate_copy(get_database_url()))
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    with tempfile.TemporaryDirectory() as directory:
        session_path = Path(directory) / "server.pyisession"
        run = run_once(
            LABEL,
            database_url,
            sha,
            server_command=[sys.executable, "-m", "scripts.profile_server"],
            server_env={"PYTHONPATH": ".", "PROFILE_SESSION": str(session_path)},
        )
        session = Session.load(str(session_path))
    database = asyncio.run(database_stats(database_url))
    stats = load_stats()

    root = session.root_frame(trim_stem=False)
    total, own = aggregate(root)
    waiting = select_time(root)
    duration = session.duration
    busy = duration - waiting
    app_total = sorted(
        ((key, value) for key, value in total.items() if key[1].startswith("app/")),
        key=lambda item: item[1],
        reverse=True,
    )[:TOP]
    own_top = sorted(own.items(), key=lambda item: item[1], reverse=True)[:TOP]

    version = run["version"]
    version_sha = version["sha"] if isinstance(version, dict) else version
    aggregated = next(item for item in stats if item["Name"] == "Aggregated")
    requests = int(aggregated["Request Count"])
    latency_ms = float(aggregated["Average Response Time"])
    busy_ms = busy * 1000 / requests
    db_ms = database["active_ms"] / requests

    lines = [
        "# Профіль сервера під навантаженням",
        "",
        f"`/version`: `{version_sha}`. Згенеровано `make profile`.",
        "",
        "## Параметри",
        "",
        (
            f"- Один прогін `make load`: {USERS} користувачів, spawn rate {SPAWN_RATE}/с, "
            f"{DURATION_SECONDS} с, свіжа копія `{LOAD_DATABASE}`."
        ),
        (
            f"- pyinstrument у процесі uvicorn на весь час роботи, інтервал "
            f"{INTERVAL_SECONDS * 1000:.0f} мс, `async_mode=disabled` (головний потік)."
        ),
        (
            "- Час у селекторі (`selectors.select`) = event loop чекає на сокети "
            "(відповіді БД або нові запити locust)."
        ),
        (
            "- Час БД: `pg_stat_database.active_time` бази після прогону "
            "(виконання SQL на сервері БД, сума по з'єднаннях)."
        ),
        "",
        "## Затримки під профайлером",
        "",
        "| Ендпоінт | Запитів | p50 | p95 | p99 | rps |",
        "|----------|---------|-----|-----|-----|-----|",
    ]
    for item in stats:
        lines.append(
            f"| {item['Name']} | {item['Request Count']} | {item['50%']} | "
            f"{item['95%']} | {item['99%']} | {float(item['Requests/s']):.1f} |"
        )
    lines += [
        "",
        "## CPU проти очікування",
        "",
        "| Показник | Значення |",
        "|----------|----------|",
        f"| Тривалість сесії профайлера, с | {duration:.2f} |",
        f"| CPU процесу за pyinstrument, с | {session.cpu_time:.2f} |",
        f"| Виконання коду (поза селектором), с | {busy:.2f} ({busy / duration:.1%}) |",
        f"| Очікування в селекторі, с | {waiting:.2f} ({waiting / duration:.1%}) |",
        f"| Запитів | {requests} |",
        f"| Середня затримка запиту (locust), мс | {latency_ms:.2f} |",
        f"| Виконання коду на запит, мс | {busy_ms:.2f} |",
        f"| Час БД (`active_time`), с | {database['active_ms'] / 1000:.2f} |",
        f"| Час БД на запит, мс | {db_ms:.2f} |",
        (
            f"| Комітів / відкатів | {database['commits']:.0f} / "
            f"{database['rollbacks']:.0f} |"
        ),
        f"| Комітів на запит | {database['commits'] / requests:.2f} |",
        "",
        "## Топ функцій застосунку за сумарним часом",
        "",
        f"Частка від часу виконання коду ({busy:.2f} с).",
        "",
        "| Функція | Файл | с | Частка |",
        "|---------|------|---|--------|",
        *(row(key, value, busy) for key, value in app_total),
        "",
        "## Топ функцій за власним часом",
        "",
        f"Частка від тривалості сесії ({duration:.2f} с).",
        "",
        "| Функція | Файл | с | Частка |",
        "|---------|------|---|--------|",
        *(row(key, value, duration) for key, value in own_top),
        "",
    ]
    counts = {item["Name"]: int(item["Request Count"]) for item in stats}
    lines += [
        "## Кандидати",
        "",
        (
            f"Сумарний час виконання коду функції, частка від {busy:.2f} с і час на "
            "запит, який її викликає."
        ),
        "",
        "| Кандидат | Функція | с | Частка | Запитів з викликом | мс на запит |",
        "|----------|---------|---|--------|--------------------|-------------|",
    ]
    for title, function, file_path, endpoints in CANDIDATES:
        seconds = sum(
            value
            for (name, path, _), value in total.items()
            if name == function and path == file_path
        )
        calls = sum(counts.get(endpoint, 0) for endpoint in endpoints)
        lines.append(
            f"| {title} | `{function}` | {seconds:.2f} | {seconds / busy:.1%} | "
            f"{calls} | {seconds * 1000 / calls:.2f} |"
        )
    lines.append("")
    REPORT_OUTPUT.write_text("\n".join(lines))
    TREE_OUTPUT.write_text(session_text(session))
    print(REPORT_OUTPUT.read_text())


def session_text(session: Session) -> str:
    renderer = ConsoleRenderer(unicode=True, color=False, short_mode=False)
    return str(renderer.render(session))


if __name__ == "__main__":
    main()
