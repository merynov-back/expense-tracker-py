"""Static test data, inserted into the test database by tests/conftest.py."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from app.categories.models import Category
from app.expenses.models import Expense
from app.users.models import User

CREATED_AT = datetime(2026, 1, 1, tzinfo=UTC)

ADMIN_ID = UUID("00000000-0000-0000-0000-000000000001")
MEMBER_ID = UUID("00000000-0000-0000-0000-000000000002")
OTHER_MEMBER_ID = UUID("00000000-0000-0000-0000-000000000003")

ADVERTISING_ID = UUID("00000000-0000-0000-0000-000000000011")
EVENTS_ID = UUID("00000000-0000-0000-0000-000000000012")
PRINT_ID = UUID("00000000-0000-0000-0000-000000000013")

MEMBER_EXPENSE_ID = UUID("00000000-0000-0000-0000-000000000021")
MEMBER_EUR_EXPENSE_ID = UUID("00000000-0000-0000-0000-000000000022")
OTHER_MEMBER_EXPENSE_ID = UUID("00000000-0000-0000-0000-000000000023")

CAMPAIGN = "spring-2026"


def seed_users() -> list[User]:
    return [
        User(
            id=ADMIN_ID,
            email="admin@example.com",
            full_name="Admin",
            role="admin",
            is_active=True,
            created_at=CREATED_AT,
        ),
        User(
            id=MEMBER_ID,
            email="member@example.com",
            full_name="Member",
            role="member",
            is_active=True,
            created_at=CREATED_AT,
        ),
        User(
            id=OTHER_MEMBER_ID,
            email="other@example.com",
            full_name="Other Member",
            role="member",
            is_active=True,
            created_at=CREATED_AT,
        ),
    ]


def _category(category_id: UUID, name: str) -> Category:
    return Category(
        id=category_id,
        name=name,
        description=None,
        is_archived=False,
        created_by=ADMIN_ID,
        created_at=CREATED_AT,
        updated_at=CREATED_AT,
    )


def seed_categories() -> list[Category]:
    return [
        _category(ADVERTISING_ID, "Advertising"),
        _category(EVENTS_ID, "Events"),
        _category(PRINT_ID, "Print"),
    ]


def _expense(
    expense_id: UUID,
    category_id: UUID,
    amount: str,
    currency: str,
    spent_on: date,
    created_by: UUID,
) -> Expense:
    return Expense(
        id=expense_id,
        campaign=CAMPAIGN,
        category_id=category_id,
        amount=Decimal(amount),
        currency=currency,
        spent_on=spent_on,
        note=None,
        created_by=created_by,
        created_at=CREATED_AT,
        updated_at=CREATED_AT,
        version=1,
    )


def seed_expenses() -> list[Expense]:
    return [
        _expense(
            MEMBER_EXPENSE_ID,
            ADVERTISING_ID,
            "100.00",
            "USD",
            date(2026, 3, 1),
            MEMBER_ID,
        ),
        _expense(
            MEMBER_EUR_EXPENSE_ID,
            ADVERTISING_ID,
            "50.50",
            "EUR",
            date(2026, 3, 2),
            MEMBER_ID,
        ),
        _expense(
            OTHER_MEMBER_EXPENSE_ID,
            EVENTS_ID,
            "200.00",
            "USD",
            date(2026, 3, 5),
            OTHER_MEMBER_ID,
        ),
    ]
