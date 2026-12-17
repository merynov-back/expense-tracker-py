from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

Campaign = Annotated[str, Field(max_length=100)]
Amount = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]


class Expense(Base):
    __tablename__ = "expenses"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_expenses_amount_positive"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_expenses_currency"),
        CheckConstraint("version >= 1", name="ck_expenses_version"),
        Index("ix_expenses_campaign_spent_on", "campaign", "spent_on"),
        Index("ix_expenses_category_id", "category_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    campaign: Mapped[str] = mapped_column(String(100))
    category_id: Mapped[UUID] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT")
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(CHAR(3))
    spent_on: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    version: Mapped[int] = mapped_column(Integer, server_default=text("1"))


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
