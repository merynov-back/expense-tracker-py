from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

from app.categories.models import Category
from app.core.log import get_logger

logger = get_logger(__name__)


class CategoriesRepository:
    """In-memory storage (prototype without DB)."""

    def __init__(self, categories: list[Category]) -> None:
        self._categories = {category.id: category for category in categories}

    async def get(self, category_id: UUID) -> Category | None:
        logger.info("get category %s", category_id)
        return self._categories.get(category_id)

    async def archive(self, category_id: UUID) -> Category | None:
        logger.info("archive category %s", category_id)
        category = self._categories.get(category_id)
        if category is None:
            return None
        updated = replace(category, is_archived=True, updated_at=datetime.now(UTC))
        self._categories[category_id] = updated
        return updated

    async def delete(self, category_id: UUID) -> bool:
        logger.info("delete category %s", category_id)
        return self._categories.pop(category_id, None) is not None
