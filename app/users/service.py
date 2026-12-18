from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user_id
from app.core.db import TransactionDep, TransactionRunner
from app.core.errors import ForbiddenError, NotFoundError, UnauthorizedError
from app.core.log import get_logger
from app.users.models import User
from app.users.repository import UsersRepository

__all__ = [
    "User",
    "UsersService",
    "get_current_user",
    "get_users_service",
    "require_admin",
]

logger = get_logger(__name__)


class UsersService:
    def __init__(self, tx: TransactionRunner) -> None:
        self._tx = tx

    async def authenticate(self, user_id: UUID) -> User:
        logger.info("authenticate user %s", user_id)

        async def work(session: AsyncSession) -> User | None:
            return await UsersRepository(session).get(user_id)

        user = await self._tx.run(work)
        if user is None:
            raise UnauthorizedError("Unknown user")
        if not user.is_active:
            raise ForbiddenError("User is deactivated")
        return user

    async def deactivate(self, user_id: UUID) -> User:
        logger.info("deactivate user %s", user_id)

        async def work(session: AsyncSession) -> User:
            user = await UsersRepository(session).deactivate(user_id)
            if user is None:
                raise NotFoundError("User not found")
            return user

        return await self._tx.run(work, retry=True)


def get_users_service(tx: TransactionDep) -> UsersService:
    return UsersService(tx)


async def get_current_user(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[UsersService, Depends(get_users_service)],
) -> User:
    return await service.authenticate(user_id)


async def require_admin(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role != "admin":
        raise ForbiddenError("Admin role required")
    return user
