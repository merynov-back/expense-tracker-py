from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.categories.models import Category, CategoryOut
from app.categories.service import CategoriesService, get_categories_service
from app.core.log import get_logger
from app.users.service import Principal, require_admin

logger = get_logger(__name__)

router = APIRouter(prefix="/categories", tags=["categories"])

Service = Annotated[CategoriesService, Depends(get_categories_service)]
Admin = Annotated[Principal, Depends(require_admin)]


@router.post("/{category_id}/archive", response_model=CategoryOut)
async def archive_category(category_id: UUID, _: Admin, service: Service) -> Category:
    logger.info("POST /categories/%s/archive", category_id)
    return await service.archive(category_id)


@router.delete("/{category_id}", status_code=204)
async def delete_category(category_id: UUID, _: Admin, service: Service) -> None:
    logger.info("DELETE /categories/%s", category_id)
    await service.delete(category_id)
