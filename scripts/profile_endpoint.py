"""make profile: pyinstrument for one request of the slowest endpoint from make load.

Slowest = highest p95 averaged over the runs in docs/perf/raw/run*_stats.csv. The
request goes in-process through ASGITransport to the database copy left by make load;
one unprofiled request first opens the connection pool.
"""

import asyncio
import csv
import json
from collections import defaultdict
from pathlib import Path
from uuid import uuid4

import httpx2
from pyinstrument import Profiler
from sqlalchemy.engine import make_url

from app.core.config import get_database_url
from app.main import create_app
from scripts.run_load import LOAD_DATABASE, RAW_DIR
from scripts.seed_load import campaign, category_id, expense_id, user_id

OUTPUT = Path("docs/perf/profile.txt")
INTERVAL_SECONDS = 0.0001
MEMBER = 0


def slowest_endpoint() -> tuple[str, float]:
    p95: dict[str, list[float]] = defaultdict(list)
    for path in sorted(RAW_DIR.glob("run*_stats.csv")):
        with path.open() as file:
            for row in csv.DictReader(file):
                if row["Name"] != "Aggregated":
                    p95[row["Name"]].append(float(row["95%"]))
    if not p95:
        raise SystemExit("no load stats, run make load first")
    name = max(p95, key=lambda key: sum(p95[key]) / len(p95[key]))
    return name, sum(p95[name]) / len(p95[name])


async def send(client: httpx2.AsyncClient, name: str, attempt: int) -> int:
    if name == "GET /expenses/summary":
        params = {"campaign": campaign(0), "from": "2026-03-01", "to": "2026-03-31"}
        response = await client.get("/expenses/summary", params=params)
    elif name == "POST /expenses":
        body = {
            "campaign": campaign(0),
            "category_id": str(category_id(0)),
            "amount": "10.00",
            "currency": "USD",
            "spent_on": "2026-03-01",
        }
        response = await client.post(
            "/expenses", json=body, headers={"Idempotency-Key": str(uuid4())}
        )
    elif name == "PATCH /expenses/{id}":
        target = f"/expenses/{expense_id(MEMBER + attempt * 50)}"
        response = await client.patch(target, json={"version": 1, "amount": "11.00"})
    else:
        response = await client.get("/ready")
    return response.status_code


async def main() -> None:
    name, p95 = slowest_endpoint()
    url = make_url(get_database_url()).set(database=LOAD_DATABASE)
    app = create_app(url.render_as_string(hide_password=False))
    transport = httpx2.ASGITransport(app=app)
    headers = {"X-User-Id": str(user_id(MEMBER))}
    async with (
        app.router.lifespan_context(app),
        httpx2.AsyncClient(
            transport=transport, base_url="http://profile", headers=headers
        ) as client,
    ):
        warmup_status = await send(client, name, 0)
        profiler = Profiler(interval=INTERVAL_SECONDS, async_mode="enabled")
        with profiler:
            status = await send(client, name, 1)
    report = profiler.output_text(unicode=True, color=False)
    header = {
        "endpoint": name,
        "p95_ms_avg_over_runs": round(p95, 1),
        "warmup_status": warmup_status,
        "profiled_status": status,
        "interval_seconds": INTERVAL_SECONDS,
    }
    OUTPUT.write_text(json.dumps(header, indent=2) + "\n" + report)
    print(OUTPUT.read_text())


if __name__ == "__main__":
    asyncio.run(main())
