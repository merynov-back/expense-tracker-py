from typing import Annotated
from uuid import UUID

from expense_auth import (
    Authenticator,
    InactivePrincipal,
    Principal,
    UnknownPrincipal,
)
from fastapi import Depends, Request

from app.core.auth import get_current_user_id
from app.core.config import get_auth_cache_ttl_seconds
from app.core.db import Session, TransactionDep, TransactionRunner
from app.core.errors import ForbiddenError, NotFoundError, UnauthorizedError
from app.core.log import get_logger
from app.users.models import User
from app.users.repository import UsersRepository

__all__ = [
    "Principal",
    "User",
    "UsersService",
    "create_authenticator",
    "get_current_user",
    "get_users_service",
    "require_admin",
]

logger = get_logger(__name__)


class UserPrincipalStore:
    """PrincipalStore for expense_auth: users table through tx.run."""

    def __init__(self, tx: TransactionRunner) -> None:
        self._tx = tx

    async def get(self, principal_id: UUID) -> Principal | None:
        async def work(session: Session) -> Principal | None:
            user = await UsersRepository(session).get(principal_id)
            if user is None:
                return None
            return Principal(id=user.id, role=user.role, is_active=user.is_active)

        return await self._tx.run(work)


def create_authenticator(tx: TransactionRunner) -> Authenticator:
    """Created once per application, in the lifespan (adr/0006)."""
    return Authenticator(UserPrincipalStore(tx), get_auth_cache_ttl_seconds())


def get_authenticator(request: Request) -> Authenticator:
    authenticator: Authenticator = request.app.state.authenticator
    return authenticator


AuthenticatorDep = Annotated[Authenticator, Depends(get_authenticator)]


class UsersService:
    def __init__(self, tx: TransactionRunner, authenticator: Authenticator) -> None:
        self._tx = tx
        self._authenticator = authenticator

    async def authenticate(self, user_id: UUID) -> Principal:
        logger.info("authenticate user %s", user_id)
        try:
            return await self._authenticator.authenticate(user_id)
        except UnknownPrincipal as exc:
            raise UnauthorizedError("Unknown user") from exc
        except InactivePrincipal as exc:
            raise ForbiddenError("User is deactivated") from exc

    async def deactivate(self, user_id: UUID) -> User:
        logger.info("deactivate user %s", user_id)

        async def work(session: Session) -> User:
            user = await UsersRepository(session).deactivate(user_id)
            if user is None:
                raise NotFoundError("User not found")
            return user

        user = await self._tx.run(work, retry=True)
        # After commit, so a cached active principal is not served on this process.
        self._authenticator.invalidate(user_id)
        return user


def get_users_service(
    tx: TransactionDep, authenticator: AuthenticatorDep
) -> UsersService:
    return UsersService(tx, authenticator)


async def get_current_user(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[UsersService, Depends(get_users_service)],
) -> Principal:
    return await service.authenticate(user_id)


async def require_admin(
    user: Annotated[Principal, Depends(get_current_user)],
) -> Principal:
    if user.role != "admin":
        raise ForbiddenError("Admin role required")
    return user
