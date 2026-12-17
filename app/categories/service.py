from uuid import UUID

from app.categories.models import Category
from app.categories.repository import CategoriesRepository, CategoryInUseError
from app.core.db import SessionDep
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.log import get_logger

logger = get_logger(__name__)


class CategoriesService:
    def __init__(self, repository: CategoriesRepository) -> None:
        self._repository = repository

    async def ensure_active(self, category_id: UUID) -> None:
        logger.info("ensure category %s is active", category_id)
        category = await self._repository.get(category_id)
        if category is None or category.is_archived:
            raise UnprocessableError("Category does not exist or is archived")

    async def archive(self, category_id: UUID) -> Category:
        logger.info("archive category %s", category_id)
        category = await self._repository.archive(category_id)
        if category is None:
            raise NotFoundError("Category not found")
        return category

    async def delete(self, category_id: UUID) -> None:
        logger.info("delete category %s", category_id)
        if await self._repository.has_expenses(category_id):
            raise ConflictError("Category has expenses")
        try:
            deleted = await self._repository.delete(category_id)
        except CategoryInUseError as exc:
            # An expense appeared after the EXISTS check: FK RESTRICT protects.
            raise ConflictError("Category has expenses") from exc
        if not deleted:
            raise NotFoundError("Category not found")


def get_categories_service(session: SessionDep) -> CategoriesService:
    return CategoriesService(CategoriesRepository(session))
