from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.log import get_logger
from app.users.models import UserOut
from app.users.service import (
    Principal,
    User,
    UsersService,
    get_users_service,
    require_admin,
)

logger = get_logger(__name__)

router = APIRouter(prefix="/users", tags=["users"])


@router.post("/{user_id}/deactivate", response_model=UserOut)
async def deactivate_user(
    user_id: UUID,
    _: Annotated[Principal, Depends(require_admin)],
    service: Annotated[UsersService, Depends(get_users_service)],
) -> User:
    logger.info("POST /users/%s/deactivate", user_id)
    return await service.deactivate(user_id)
