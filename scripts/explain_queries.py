"""make explain: EXPLAIN (ANALYZE, BUFFERS) of key queries on the seed-load volume.

Statements are built the same way as in the repositories. Each runs once unmeasured
to warm the cache, then once measured; everything is rolled back, data is unchanged.
"""

import asyncio
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine
from sqlalchemy.sql import Executable

from app.categories.models import Category
from app.core.config import get_database_url
from app.expenses.models import Expense
from scripts.seed_load import campaign, category_id, expense_id

LOCAL_HOSTS = {"localhost", "127.0.0.1"}
OUTPUT = Path("docs/perf/explain.md")
EXPENSE_ID = expense_id(0)
CATEGORY_ID = category_id(0)

QUERIES: list[tuple[str, Any]] = [
    (
        "GET /expenses/summary",
        select(
            Expense.category_id,
            Expense.currency,
            func.sum(Expense.amount).label("total"),
        )
        .where(
            Expense.campaign == campaign(0),
            Expense.spent_on.between(date(2026, 3, 1), date(2026, 3, 31)),
        )
        .group_by(Expense.category_id, Expense.currency),
    ),
    (
        "PATCH /expenses/{id}: select by id",
        select(Expense).where(Expense.id == EXPENSE_ID),
    ),
    (
        "PATCH /expenses/{id}: update with version",
        update(Expense)
        .where(Expense.id == EXPENSE_ID, Expense.version == 1)
        .values(amount=Decimal("11.00"), version=Expense.version + 1)
        .values(updated_at=func.now())
        .returning(Expense),
    ),
    (
        "Category check (ensure_active)",
        select(Category).where(Category.id == CATEGORY_ID),
    ),
]


async def explain(connection: AsyncConnection, statement: Executable) -> str:
    compiled = statement.compile(dialect=connection.dialect)
    sql = str(compiled)
    params = tuple(compiled.params[name] for name in compiled.positiontup or [])
    # Warm-up and measurement in separate rolled-back transactions, so the
    # measured UPDATE still finds version 1.
    async with connection.begin() as transaction:
        await connection.exec_driver_sql(sql, params)
        await transaction.rollback()
    async with connection.begin() as transaction:
        result = await connection.exec_driver_sql(
            f"EXPLAIN (ANALYZE, BUFFERS) {sql}", params
        )
        plan = "\n".join(row[0] for row in result)
        await transaction.rollback()
    return f"```sql\n{sql}\n```\n\nParams: `{params}`\n\n```\n{plan}\n```\n"


async def main() -> None:
    url = get_database_url()
    host = make_url(url).host
    if host not in LOCAL_HOSTS:
        raise SystemExit(f"make explain is for a local database only, got {host!r}")
    engine = create_async_engine(url)
    sections = []
    try:
        async with engine.connect() as connection:
            version = (await connection.execute(text("SHOW server_version"))).scalar()
            rows = (
                await connection.execute(text("SELECT count(*) FROM expenses"))
            ).scalar()
            indexes = (
                (
                    await connection.execute(
                        text(
                            "SELECT indexname FROM pg_indexes "
                            "WHERE tablename = 'expenses' ORDER BY indexname"
                        )
                    )
                )
                .scalars()
                .all()
            )
            await connection.rollback()
            for title, statement in QUERIES:
                plan = await explain(connection, statement)
                sections.append(f"## {title}\n\n{plan}")
    finally:
        await engine.dispose()
    header = (
        "# EXPLAIN ANALYZE\n\n"
        "Згенеровано `make explain` на локальній БД після `make seed-load`. "
        "Кожен запит виконано один раз для прогріву кешу, потім виміряно; "
        "усе відкочено.\n\n"
        f"- PostgreSQL: {version}\n"
        f"- Рядків у `expenses`: {rows}\n"
        f"- Індекси `expenses`: {', '.join(f'`{name}`' for name in indexes)}\n\n"
    )
    OUTPUT.write_text(header + "\n".join(sections))
    print(OUTPUT.read_text())


if __name__ == "__main__":
    asyncio.run(main())
