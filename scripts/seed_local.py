"""make seed: test data for a local database only; not copied into the image."""

import asyncio

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_database_url
from tests.seed import seed_categories, seed_expenses, seed_users

LOCAL_HOSTS = {"localhost", "127.0.0.1"}


async def main() -> None:
    url = get_database_url()
    host = make_url(url).host
    if host not in LOCAL_HOSTS:
        raise SystemExit(f"make seed is for a local database only, got host {host!r}")
    engine = create_async_engine(url)
    try:
        async with AsyncSession(engine) as session, session.begin():
            # merge keeps the seed idempotent: existing rows are updated.
            for objects in (seed_users(), seed_categories(), seed_expenses()):
                for item in objects:
                    await session.merge(item)
                await session.flush()
    finally:
        await engine.dispose()
    print("seed: users, categories and expenses are in place")


if __name__ == "__main__":
    asyncio.run(main())
