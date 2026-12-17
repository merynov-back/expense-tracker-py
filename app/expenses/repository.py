from collections import defaultdict
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.core.log import get_logger
from app.expenses.models import Expense, SummaryRow

logger = get_logger(__name__)


class ExpensesRepository:
    """In-memory storage (prototype without DB)."""

    def __init__(self, expenses: list[Expense]) -> None:
        self._expenses = {expense.id: expense for expense in expenses}

    async def add(self, expense: Expense) -> Expense:
        logger.info("add expense %s", expense.id)
        self._expenses[expense.id] = expense
        return expense

    async def get(self, expense_id: UUID) -> Expense | None:
        logger.info("get expense %s", expense_id)
        return self._expenses.get(expense_id)

    async def update(
        self, expense_id: UUID, version: int, changes: dict[str, Any]
    ) -> Expense | None:
        """Same semantics as UPDATE ... WHERE id = :id AND version = :version."""
        logger.info("update expense %s version %s", expense_id, version)
        current = self._expenses.get(expense_id)
        if current is None or current.version != version:
            return None
        updated = replace(
            current,
            **changes,
            version=current.version + 1,
            updated_at=datetime.now(UTC),
        )
        self._expenses[expense_id] = updated
        return updated

    async def delete(self, expense_id: UUID) -> bool:
        logger.info("delete expense %s", expense_id)
        return self._expenses.pop(expense_id, None) is not None

    async def has_expenses(self, category_id: UUID) -> bool:
        logger.info("check expenses in category %s", category_id)
        return any(e.category_id == category_id for e in self._expenses.values())

    async def summary(
        self, campaign: str, date_from: date, date_to: date
    ) -> list[SummaryRow]:
        """GROUP BY category_id, currency; no currency conversion."""
        logger.info("summary campaign=%s from=%s to=%s", campaign, date_from, date_to)
        totals: dict[tuple[UUID, str], Decimal] = defaultdict(Decimal)
        for e in self._expenses.values():
            if e.campaign == campaign and date_from <= e.spent_on <= date_to:
                totals[(e.category_id, e.currency)] += e.amount
        return [
            SummaryRow(category_id=category_id, currency=currency, total=total)
            for (category_id, currency), total in totals.items()
        ]
