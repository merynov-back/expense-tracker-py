"""make data: idempotent data migrations, separate from schema migrations."""

import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_database_url

STEPS = [
    (
        "trim spaces in expenses.campaign",
        (
            "UPDATE expenses SET campaign = btrim(campaign) "
            "WHERE campaign <> btrim(campaign)"
        ),
    ),
]


async def main() -> None:
    engine = create_async_engine(get_database_url())
    try:
        for name, statement in STEPS:
            async with engine.begin() as connection:
                result = await connection.execute(text(statement))
            print(f"{name}: {result.rowcount} row(s) updated")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
