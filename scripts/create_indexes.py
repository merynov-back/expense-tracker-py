"""make indexes: indexes outside migrations, CONCURRENTLY and outside a transaction."""

import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_database_url

INDEXES = [
    (
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_expenses_created_by "
        "ON expenses (created_by)"
    ),
]


async def main() -> None:
    # CREATE INDEX CONCURRENTLY cannot run inside a transaction block.
    engine = create_async_engine(get_database_url(), isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as connection:
            for statement in INDEXES:
                print(statement)
                await connection.execute(text(statement))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
