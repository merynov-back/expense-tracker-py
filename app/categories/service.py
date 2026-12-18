from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.categories.models import Category
from app.categories.repository import CategoriesRepository, CategoryInUseError
from app.core.db import TransactionDep, TransactionRunner
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.log import get_logger

logger = get_logger(__name__)


class CategoriesService:
    def __init__(self, tx: TransactionRunner) -> None:
        self._tx = tx

    async def ensure_active(self, session: AsyncSession, category_id: UUID) -> None:
        """Runs inside the caller's transaction (e.g. expense create/update)."""
        logger.info("ensure category %s is active", category_id)
        category = await CategoriesRepository(session).get(category_id)
        if category is None or category.is_archived:
            raise UnprocessableError("Category does not exist or is archived")

    async def archive(self, category_id: UUID) -> Category:
        logger.info("archive category %s", category_id)

        async def work(session: AsyncSession) -> Category:
            category = await CategoriesRepository(session).archive(category_id)
            if category is None:
                raise NotFoundError("Category not found")
            return category

        return await self._tx.run(work, retry=True)

    async def delete(self, category_id: UUID) -> None:
        logger.info("delete category %s", category_id)

        async def work(session: AsyncSession) -> None:
            repository = CategoriesRepository(session)
            if await repository.has_expenses(category_id):
                raise ConflictError("Category has expenses")
            try:
                deleted = await repository.delete(category_id)
            except CategoryInUseError as exc:
                # An expense appeared after the EXISTS check: FK RESTRICT protects.
                raise ConflictError("Category has expenses") from exc
            if not deleted:
                raise NotFoundError("Category not found")

        await self._tx.run(work)


def get_categories_service(tx: TransactionDep) -> CategoriesService:
    return CategoriesService(tx)
