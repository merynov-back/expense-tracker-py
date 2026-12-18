from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.log import get_logger
from app.users.models import User

logger = get_logger(__name__)


class UsersRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, user_id: UUID) -> User | None:
        logger.info("get user %s", user_id)
        user = await self._session.get(User, user_id)
        logger.info("get user %s: %s", user_id, "found" if user else "not found")
        return user

    async def deactivate(self, user_id: UUID) -> User | None:
        logger.info("deactivate user %s", user_id)
        statement = (
            update(User)
            .where(User.id == user_id)
            .values(is_active=False)
            .returning(User)
            .execution_options(populate_existing=True)
        )
        user = (await self._session.scalars(statement)).one_or_none()
        logger.info("deactivate user %s: %d row(s) affected", user_id, int(bool(user)))
        return user
