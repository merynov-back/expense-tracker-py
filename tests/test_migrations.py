import asyncio
import threading
import time

import asyncpg
import pytest
from alembic.config import Config

from alembic import command
from app.core.db import _sqlstate
from tests.conftest import TEST_DATABASE_URL

LOCK_HOLD_LIMIT_SECONDS = 15


def hold_lock(table: str, locked: threading.Event, release: threading.Event) -> None:
    """Another transaction holding ACCESS EXCLUSIVE on the table."""

    async def run() -> None:
        dsn = TEST_DATABASE_URL.replace("postgresql+asyncpg", "postgresql")
        connection = await asyncpg.connect(dsn)
        try:
            transaction = connection.transaction()
            await transaction.start()
            await connection.execute(f"LOCK TABLE {table} IN ACCESS EXCLUSIVE MODE")
            locked.set()
            # Released by the test; the limit stops a hanging migration.
            await asyncio.to_thread(release.wait, LOCK_HOLD_LIMIT_SECONDS)
            await transaction.rollback()
        finally:
            await connection.close()

    asyncio.run(run())


def test_migration_fails_fast_when_table_is_locked(migrated_database: None) -> None:
    config = Config("alembic.ini")
    # 0002 creates idempotency_keys with FK to users: it needs a lock on users.
    command.downgrade(config, "0001")
    locked, release = threading.Event(), threading.Event()
    holder = threading.Thread(target=hold_lock, args=("users", locked, release))
    holder.start()
    try:
        assert locked.wait(10)
        started = time.monotonic()
        with pytest.raises(Exception) as raised:
            command.upgrade(config, "head")
        elapsed = time.monotonic() - started
    finally:
        release.set()
        holder.join()
        command.upgrade(config, "head")

    assert _sqlstate(raised.value) == "55P03"
    assert elapsed < 10
