import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CHAR, DateTime, ForeignKey, Integer, String, func, select
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.errors import ConflictError
from app.core.log import get_logger

logger = get_logger(__name__)

KEY_MAX_LENGTH = 255


class IdempotencyKey(Base):
    """Idempotency-Key storage (ADR 0003, A1)."""

    __tablename__ = "idempotency_keys"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True
    )
    key: Mapped[str] = mapped_column(String(KEY_MAX_LENGTH), primary_key=True)
    request_hash: Mapped[str] = mapped_column(CHAR(64))
    response_status: Mapped[int | None] = mapped_column(Integer)
    response_body: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


@dataclass(frozen=True)
class StoredResponse:
    status_code: int
    body: dict[str, Any]


def request_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


async def claim(
    session: AsyncSession, user_id: UUID, key: str, payload_hash: str
) -> StoredResponse | None:
    """Claims the key in the current transaction.

    Returns None if the key is new (the caller does the work and calls save).
    A concurrent transaction with the same key waits on the primary key until
    the first one commits, then gets the stored response instead of a duplicate.
    """
    logger.info("claim idempotency key for user %s", user_id)
    inserted = await session.scalar(
        insert(IdempotencyKey)
        .values(user_id=user_id, key=key, request_hash=payload_hash)
        .on_conflict_do_nothing(index_elements=["user_id", "key"])
        .returning(IdempotencyKey.key)
    )
    if inserted is not None:
        return None
    stored = await session.scalar(
        select(IdempotencyKey).where(
            IdempotencyKey.user_id == user_id, IdempotencyKey.key == key
        )
    )
    if stored is None or stored.request_hash != payload_hash:
        raise ConflictError("Idempotency-Key was already used with a different body")
    if stored.response_status is None or stored.response_body is None:
        raise ConflictError("Request with this Idempotency-Key is still in progress")
    logger.info("replay stored response for idempotency key")
    return StoredResponse(stored.response_status, stored.response_body)


async def save(
    session: AsyncSession, user_id: UUID, key: str, response: StoredResponse
) -> None:
    """Stores the response in the same transaction as the business change."""
    logger.info("save response for idempotency key")
    stored = await session.get(IdempotencyKey, (user_id, key))
    if stored is None:
        raise RuntimeError("idempotency key must be claimed before save")
    stored.response_status = response.status_code
    stored.response_body = response.body
    await session.flush()
