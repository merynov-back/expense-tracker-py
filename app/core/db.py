from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.log import get_logger

logger = get_logger(__name__)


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


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One transaction per request: commit on success, rollback on error."""
    sessionmaker: async_sessionmaker[AsyncSession] = request.app.state.sessionmaker
    async with sessionmaker() as session, session.begin():
        yield session


# scope="function": commit/rollback happens before the response is sent.
SessionDep = Annotated[AsyncSession, Depends(get_session, scope="function")]
