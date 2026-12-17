from dataclasses import replace
from uuid import UUID

from app.core.log import get_logger
from app.users.models import User

logger = get_logger(__name__)


class UsersRepository:
    """In-memory storage (prototype without DB)."""

    def __init__(self, users: list[User]) -> None:
        self._users = {user.id: user for user in users}

    async def get(self, user_id: UUID) -> User | None:
        logger.info("get user %s", user_id)
        return self._users.get(user_id)

    async def deactivate(self, user_id: UUID) -> User | None:
        logger.info("deactivate user %s", user_id)
        user = self._users.get(user_id)
        if user is None:
            return None
        updated = replace(user, is_active=False)
        self._users[user_id] = updated
        return updated
