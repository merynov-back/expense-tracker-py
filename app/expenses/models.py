from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Campaign = Annotated[str, Field(max_length=100)]
Amount = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]


@dataclass
class Expense:
    id: UUID
    campaign: str
    category_id: UUID
    amount: Decimal
    currency: str
    spent_on: date
    note: str | None
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    version: int


class ExpenseCreate(BaseModel):
    campaign: Campaign
    category_id: UUID
    amount: Amount
    currency: Currency
    spent_on: date
    note: str | None = None


NOT_NULL_FIELDS = ("campaign", "category_id", "amount", "currency", "spent_on")


class ExpenseUpdate(BaseModel):
    version: int = Field(ge=1)
    campaign: Campaign | None = None
    category_id: UUID | None = None
    amount: Amount | None = None
    currency: Currency | None = None
    spent_on: date | None = None
    note: str | None = None

    @model_validator(mode="after")
    def _reject_null_for_not_null_columns(self) -> Self:
        for name in NOT_NULL_FIELDS:
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    campaign: str
    category_id: UUID
    amount: Decimal
    currency: str
    spent_on: date
    note: str | None
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    version: int


class SummaryRow(BaseModel):
    category_id: UUID
    currency: str
    total: Decimal
