from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from fastapi import Request

from app.categories.service import CategoriesService
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.log import get_logger
from app.expenses.models import Expense, ExpenseCreate, ExpenseUpdate, SummaryRow
from app.expenses.repository import ExpensesRepository
from app.users.service import User

logger = get_logger(__name__)


def _ensure_author_or_admin(expense: Expense, user: User) -> None:
    if user.role != "admin" and expense.created_by != user.id:
        raise ForbiddenError("Only the author or an admin can change this expense")


class ExpensesService:
    def __init__(
        self, repository: ExpensesRepository, categories: CategoriesService
    ) -> None:
        self._repository = repository
        self._categories = categories

    async def create(self, data: ExpenseCreate, user: User) -> Expense:
        logger.info("create expense by user %s", user.id)
        await self._categories.ensure_active(data.category_id)
        now = datetime.now(UTC)
        expense = Expense(
            id=uuid4(),
            **data.model_dump(),
            created_by=user.id,
            created_at=now,
            updated_at=now,
            version=1,
        )
        return await self._repository.add(expense)

    async def update(
        self, expense_id: UUID, data: ExpenseUpdate, user: User
    ) -> Expense:
        logger.info("update expense %s by user %s", expense_id, user.id)
        current = await self._repository.get(expense_id)
        if current is None:
            raise NotFoundError("Expense not found")
        _ensure_author_or_admin(current, user)
        changes = data.model_dump(exclude_unset=True, exclude={"version"})
        if "category_id" in changes:
            await self._categories.ensure_active(changes["category_id"])
        updated = await self._repository.update(expense_id, data.version, changes)
        if updated is None:
            raise ConflictError("Version conflict")
        return updated

    async def delete(self, expense_id: UUID, user: User) -> None:
        logger.info("delete expense %s by user %s", expense_id, user.id)
        current = await self._repository.get(expense_id)
        if current is None:
            raise NotFoundError("Expense not found")
        _ensure_author_or_admin(current, user)
        await self._repository.delete(expense_id)

    async def summary(
        self, campaign: str, date_from: date, date_to: date
    ) -> list[SummaryRow]:
        logger.info("summary for campaign %s", campaign)
        return await self._repository.summary(campaign, date_from, date_to)


def get_expenses_service(request: Request) -> ExpensesService:
    service: ExpensesService = request.app.state.expenses_service
    return service
