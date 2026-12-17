from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.log import get_logger
from app.expenses.models import Expense, SummaryRow

logger = get_logger(__name__)


class ExpensesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, expense: Expense) -> Expense:
        logger.info("add expense %s", expense.id)
        self._session.add(expense)
        await self._session.flush()
        await self._session.refresh(expense)
        return expense

    async def get(self, expense_id: UUID) -> Expense | None:
        logger.info("get expense %s", expense_id)
        return await self._session.get(Expense, expense_id)

    async def update(
        self, expense_id: UUID, version: int, changes: dict[str, Any]
    ) -> Expense | None:
        """UPDATE ... WHERE id = :id AND version = :version RETURNING *."""
        logger.info("update expense %s version %s", expense_id, version)
        statement = (
            update(Expense)
            .where(Expense.id == expense_id, Expense.version == version)
            .values(**changes, version=Expense.version + 1, updated_at=func.now())
            .returning(Expense)
            .execution_options(populate_existing=True)
        )
        return (await self._session.scalars(statement)).one_or_none()

    async def delete(self, expense_id: UUID) -> bool:
        logger.info("delete expense %s", expense_id)
        statement = (
            delete(Expense).where(Expense.id == expense_id).returning(Expense.id)
        )
        return (await self._session.scalars(statement)).one_or_none() is not None

    async def summary(
        self, campaign: str, date_from: date, date_to: date
    ) -> list[SummaryRow]:
        """GROUP BY category_id, currency; no currency conversion."""
        logger.info("summary campaign=%s from=%s to=%s", campaign, date_from, date_to)
        statement = (
            select(
                Expense.category_id,
                Expense.currency,
                func.sum(Expense.amount).label("total"),
            )
            .where(
                Expense.campaign == campaign,
                Expense.spent_on.between(date_from, date_to),
            )
            .group_by(Expense.category_id, Expense.currency)
        )
        rows = await self._session.execute(statement)
        return [
            SummaryRow(category_id=category_id, currency=currency, total=total)
            for category_id, currency, total in rows
        ]
