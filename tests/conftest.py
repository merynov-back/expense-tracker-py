import asyncio
import os
from collections.abc import Iterator

# Tests use a separate database so they never overwrite expense_tracker.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://expense:expense@localhost:5435/expense_tracker_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from alembic import command
from app.main import create_app
from tests.seed import seed_categories, seed_expenses, seed_users


@pytest.fixture(scope="session")
def migrated_database() -> None:
    """Schema is created only by Alembic migrations."""
    command.upgrade(Config("alembic.ini"), "head")


async def _reset_and_seed() -> None:
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as connection:
        await connection.execute(
            text("TRUNCATE idempotency_keys, expenses, categories, users")
        )
    async with AsyncSession(engine) as session, session.begin():
        session.add_all(seed_users())
        await session.flush()
        session.add_all(seed_categories())
        await session.flush()
        session.add_all(seed_expenses())
    await engine.dispose()


@pytest.fixture
def client(migrated_database: None) -> Iterator[TestClient]:
    """App on the real database, reset to static test data for every test."""
    asyncio.run(_reset_and_seed())
    with TestClient(create_app()) as test_client:
        yield test_client
