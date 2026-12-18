from datetime import date
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends

from app.categories.service import CategoriesService, get_categories_service
from app.core.db import Session, TransactionDep, TransactionRunner
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.idempotency import StoredResponse, claim, request_hash, save
from app.core.log import get_logger
from app.expenses.models import (
    Expense,
    ExpenseCreate,
    ExpenseOut,
    ExpenseUpdate,
    SummaryRow,
)
from app.expenses.repository import ExpensesRepository
from app.users.repository import UsersRepository  # noqa: F401
from app.users.service import User

logger = get_logger(__name__)


def _ensure_author_or_admin(expense: Expense, user: User) -> None:
    if user.role != "admin" and expense.created_by != user.id:
        raise ForbiddenError("Only the author or an admin can change this expense")


class ExpensesService:
    def __init__(self, tx: TransactionRunner, categories: CategoriesService) -> None:
        self._tx = tx
        self._categories = categories

    async def create(
        self, data: ExpenseCreate, user: User, idempotency_key: str | None
    ) -> StoredResponse:
        logger.info("create expense by user %s", user.id)
        # Generated once, before the retry loop (ADR 0003).
        expense_id = uuid4()
        payload_hash = request_hash(data.model_dump(mode="json"))

        async def work(session: Session) -> StoredResponse:
            if idempotency_key is not None:
                stored = await claim(session, user.id, idempotency_key, payload_hash)
                if stored is not None:
                    return stored
            await self._categories.ensure_active(session, data.category_id)
            expense = await ExpensesRepository(session).add(
                Expense(id=expense_id, **data.model_dump(), created_by=user.id)
            )
            response = StoredResponse(
                201, ExpenseOut.model_validate(expense).model_dump(mode="json")
            )
            if idempotency_key is not None:
                await save(session, user.id, idempotency_key, response)
            return response

        return await self._tx.run(work, retry=True)

    async def update(
        self, expense_id: UUID, data: ExpenseUpdate, user: User
    ) -> Expense:
        logger.info("update expense %s by user %s", expense_id, user.id)

        async def work(session: Session) -> Expense:
            repository = ExpensesRepository(session)
            current = await repository.get(expense_id)
            if current is None:
                raise NotFoundError("Expense not found")
            _ensure_author_or_admin(current, user)
            changes = data.model_dump(exclude_unset=True, exclude={"version"})
            if "category_id" in changes:
                await self._categories.ensure_active(session, changes["category_id"])
            updated = await repository.update(expense_id, data.version, changes)
            if updated is None:
                raise ConflictError("Version conflict")
            return updated

        return await self._tx.run(work, retry=True)

    async def delete(self, expense_id: UUID, user: User) -> None:
        logger.info("delete expense %s by user %s", expense_id, user.id)

        async def work(session: Session) -> None:
            repository = ExpensesRepository(session)
            current = await repository.get(expense_id)
            if current is None:
                raise NotFoundError("Expense not found")
            _ensure_author_or_admin(current, user)
            await repository.delete(expense_id)

        await self._tx.run(work, retry=True)

    async def summary(
        self, campaign: str, date_from: date, date_to: date
    ) -> list[SummaryRow]:
        logger.info("summary for campaign %s", campaign)

        async def work(session: Session) -> list[SummaryRow]:
            return await ExpensesRepository(session).summary(
                campaign, date_from, date_to
            )

        return await self._tx.run(work, retry=True)


def get_expenses_service(
    tx: TransactionDep,
    categories: Annotated[CategoriesService, Depends(get_categories_service)],
) -> ExpensesService:
    return ExpensesService(tx, categories)
