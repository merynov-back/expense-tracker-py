"""make indexes: indexes outside migrations, CONCURRENTLY and outside a transaction."""

import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_database_url
from app.core.indexes import CONCURRENT_INDEXES


async def main() -> None:
    # CREATE INDEX CONCURRENTLY cannot run inside a transaction block.
    engine = create_async_engine(get_database_url(), isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as connection:
            for statement in CONCURRENT_INDEXES.values():
                print(statement)
                await connection.execute(text(statement))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
