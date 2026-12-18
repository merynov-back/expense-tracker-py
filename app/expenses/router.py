from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import JSONResponse

from app.core.idempotency import KEY_MAX_LENGTH
from app.core.log import get_logger
from app.expenses.models import (
    Expense,
    ExpenseCreate,
    ExpenseOut,
    ExpenseUpdate,
    SummaryRow,
)
from app.expenses.service import ExpensesService, get_expenses_service
from app.users.service import Principal, get_current_user

logger = get_logger(__name__)

router = APIRouter(prefix="/expenses", tags=["expenses"])

Service = Annotated[ExpensesService, Depends(get_expenses_service)]
CurrentUser = Annotated[Principal, Depends(get_current_user)]


@router.post("", status_code=201, response_model=ExpenseOut)
async def create_expense(
    data: ExpenseCreate,
    user: CurrentUser,
    service: Service,
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", max_length=KEY_MAX_LENGTH)
    ] = None,
) -> JSONResponse:
    logger.info("POST /expenses")
    result = await service.create(data, user, idempotency_key)
    return JSONResponse(status_code=result.status_code, content=result.body)


@router.get("/summary", response_model=list[SummaryRow])
async def get_summary(
    campaign: str,
    date_from: Annotated[date, Query(alias="from")],
    date_to: Annotated[date, Query(alias="to")],
    _: CurrentUser,
    service: Service,
) -> list[SummaryRow]:
    logger.info("GET /expenses/summary")
    return await service.summary(campaign, date_from, date_to)


@router.patch("/{expense_id}", response_model=ExpenseOut)
async def update_expense(
    expense_id: UUID, data: ExpenseUpdate, user: CurrentUser, service: Service
) -> Expense:
    logger.info("PATCH /expenses/%s", expense_id)
    return await service.update(expense_id, data, user)


@router.delete("/{expense_id}", status_code=204)
async def delete_expense(expense_id: UUID, user: CurrentUser, service: Service) -> None:
    logger.info("DELETE /expenses/%s", expense_id)
    await service.delete(expense_id, user)
