from uuid import UUID

from sqlalchemy import column, delete, exists, func, select, table, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.categories.models import Category
from app.core.log import get_logger

logger = get_logger(__name__)

# Lightweight reference to the expenses table for the EXISTS check from
# spec.md, without importing the expenses module (import-linter boundary).
expenses_table = table("expenses", column("category_id"))


class CategoryInUseError(Exception):
    """DELETE was rejected by FK ON DELETE RESTRICT (category has expenses)."""


class CategoriesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, category_id: UUID) -> Category | None:
        logger.info("get category %s", category_id)
        category = await self._session.get(Category, category_id)
        logger.info(
            "get category %s: %s", category_id, "found" if category else "not found"
        )
        return category

    async def archive(self, category_id: UUID) -> Category | None:
        logger.info("archive category %s", category_id)
        statement = (
            update(Category)
            .where(Category.id == category_id)
            .values(is_archived=True, updated_at=func.now())
            .returning(Category)
            .execution_options(populate_existing=True)
        )
        category = (await self._session.scalars(statement)).one_or_none()
        logger.info(
            "archive category %s: %d row(s) affected", category_id, int(bool(category))
        )
        return category

    async def has_expenses(self, category_id: UUID) -> bool:
        logger.info("check expenses in category %s", category_id)
        statement = select(exists().where(expenses_table.c.category_id == category_id))
        found = bool(await self._session.scalar(statement))
        logger.info(
            "check expenses in category %s: %s",
            category_id,
            "found" if found else "not found",
        )
        return found

    async def delete(self, category_id: UUID) -> bool:
        logger.info("delete category %s", category_id)
        statement = (
            delete(Category).where(Category.id == category_id).returning(Category.id)
        )
        try:
            result = await self._session.scalars(statement)
        except IntegrityError as exc:
            logger.info("delete category %s rejected by FK RESTRICT", category_id)
            raise CategoryInUseError(str(category_id)) from exc
        deleted = result.one_or_none() is not None
        logger.info("delete category %s: %d row(s) affected", category_id, int(deleted))
        return deleted
