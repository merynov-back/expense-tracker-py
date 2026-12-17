from typing import Protocol
from uuid import UUID

from fastapi import Request

from app.categories.models import Category
from app.categories.repository import CategoriesRepository
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.log import get_logger

logger = get_logger(__name__)


class CategoryUsage(Protocol):
    """Checks whether a category is referenced by expenses.

    Injected at wiring time so that categories does not import expenses
    (boundary from spec.md); in the DB version FK ON DELETE RESTRICT.
    """

    async def has_expenses(self, category_id: UUID) -> bool: ...


class CategoriesService:
    def __init__(self, repository: CategoriesRepository, usage: CategoryUsage) -> None:
        self._repository = repository
        self._usage = usage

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
        if await self._usage.has_expenses(category_id):
            raise ConflictError("Category has expenses")
        if not await self._repository.delete(category_id):
            raise NotFoundError("Category not found")


def get_categories_service(request: Request) -> CategoriesService:
    service: CategoriesService = request.app.state.categories_service
    return service
