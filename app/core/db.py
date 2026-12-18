import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import Annotated, Literal

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.errors import DATABASE_UNAVAILABLE
from app.core.log import get_logger

logger = get_logger(__name__)

# Session type re-export: routers and services do not import sqlalchemy.
Session = AsyncSession

MAX_ATTEMPTS = 3
BACKOFF_SECONDS = (0.05, 0.1)
RETRYABLE_SQLSTATES = frozenset({"40001", "40P01"})

Phase = Literal["work", "commit"]


class Base(DeclarativeBase):
    pass


def create_engine(database_url: str) -> AsyncEngine:
    return create_async_engine(database_url)


async def check_database(engine: AsyncEngine) -> None:
    """Fails application startup if the database is unavailable."""
    try:
        async with engine.connect() as connection:
            now = await connection.scalar(text("SELECT now()"))
    except Exception as exc:
        logger.error("database is unavailable: %s", exc)
        raise RuntimeError("Database is unavailable") from exc
    logger.info("database is available, now()=%s", now)


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


def _sqlstate(exc: BaseException) -> str | None:
    orig = getattr(exc, "orig", None)
    for candidate in (orig, getattr(orig, "__cause__", None)):
        code = getattr(candidate, "sqlstate", None)
        if isinstance(code, str):
            return code
    return None


def _is_retryable(exc: BaseException, phase: Phase) -> bool:
    # 40001/40P01: the server rolled the transaction back, nothing is committed.
    if _sqlstate(exc) in RETRYABLE_SQLSTATES:
        return True
    # Connection loss is retried only before COMMIT: during COMMIT the outcome
    # is unknown (ADR 0003: "обриви з'єднання до коміту").
    return phase == "work" and isinstance(exc, DATABASE_UNAVAILABLE)


class TransactionRunner:
    """Runs work(session) in its own transaction; ADR 0003, C1."""

    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def run[T](
        self,
        work: Callable[[AsyncSession], Awaitable[T]],
        *,
        retry: bool = False,
    ) -> T:
        attempts = MAX_ATTEMPTS if retry else 1
        for attempt in range(1, attempts + 1):
            logger.info("transaction attempt %d/%d", attempt, attempts)
            phase: Phase = "work"
            try:
                async with self._sessionmaker() as session:
                    try:
                        async with session.begin():
                            logger.info("transaction begin")
                            result = await work(session)
                            phase = "commit"
                    except Exception as exc:
                        if phase == "commit" and isinstance(exc, DATABASE_UNAVAILABLE):
                            logger.warning(
                                "transaction commit failed, outcome unknown (%s)",
                                type(exc).__name__,
                            )
                        else:
                            logger.warning(
                                "transaction rollback (%s, sqlstate=%s)",
                                type(exc).__name__,
                                _sqlstate(exc),
                            )
                        raise
                    logger.info("transaction commit")
                return result
            except Exception as exc:
                if attempt == attempts or not _is_retryable(exc, phase):
                    raise
                delay = BACKOFF_SECONDS[attempt - 1] * random.uniform(0.5, 1.5)
                logger.warning(
                    "transaction attempt %d/%d failed (%s, sqlstate=%s, phase=%s); "
                    "retrying in %.0f ms",
                    attempt,
                    attempts,
                    type(exc).__name__,
                    _sqlstate(exc),
                    phase,
                    delay * 1000,
                )
                await asyncio.sleep(delay)
        raise AssertionError("unreachable")


async def is_database_ready(tx: TransactionRunner) -> bool:
    """SELECT 1 for /ready; a database or connection error means "not ready"."""

    async def ping(session: AsyncSession) -> None:
        await session.execute(text("SELECT 1"))

    try:
        await tx.run(ping)
    except (DBAPIError, OSError) as exc:
        logger.warning("database is not ready (%s)", type(exc).__name__)
        return False
    return True


def get_transaction_runner(request: Request) -> TransactionRunner:
    runner: TransactionRunner = request.app.state.transaction_runner
    return runner


TransactionDep = Annotated[TransactionRunner, Depends(get_transaction_runner)]
