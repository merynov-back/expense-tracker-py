"""make seed-load: data volume from spec.md (Навантаження), local database only.

Ids are deterministic and inserts use ON CONFLICT DO NOTHING, so a rerun adds nothing.
"""

import asyncio
from datetime import date
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_database_url

LOCAL_HOSTS = {"localhost", "127.0.0.1"}

USERS = 50
CAMPAIGNS = 20
# Not set by spec.md; the minimum needed for expenses.
CATEGORIES = 10
EXPENSES = 100_000
CURRENCIES = ("USD", "EUR", "UAH")
FIRST_DAY = date(2026, 1, 1)
DAYS = 365

USER_PREFIX = "10000000-0000-0000-0000-"
CATEGORY_PREFIX = "20000000-0000-0000-0000-"
EXPENSE_PREFIX = "30000000-0000-0000-0000-"


def user_id(n: int) -> UUID:
    return UUID(f"{USER_PREFIX}{n:012d}")


def category_id(n: int) -> UUID:
    return UUID(f"{CATEGORY_PREFIX}{n:012d}")


def expense_id(n: int) -> UUID:
    return UUID(f"{EXPENSE_PREFIX}{n:012d}")


def campaign(n: int) -> str:
    return f"load-{n:02d}"


def expense_owner(n: int) -> int:
    """Index of the user who created expense n."""
    return n % USERS


USERS_SQL = """
INSERT INTO users (id, email, full_name, role, is_active)
SELECT (:prefix || lpad(g::text, 12, '0'))::uuid,
       'load-' || g || '@example.com', 'Load User ' || g, 'member', true
FROM generate_series(0, :count - 1) AS g
ON CONFLICT DO NOTHING
"""

CATEGORIES_SQL = """
INSERT INTO categories (id, name, is_archived, created_by)
SELECT (:prefix || lpad(g::text, 12, '0'))::uuid, 'Load Category ' || g, false,
       (:user_prefix || lpad('0', 12, '0'))::uuid
FROM generate_series(0, :count - 1) AS g
ON CONFLICT DO NOTHING
"""

EXPENSES_SQL = """
INSERT INTO expenses
    (id, campaign, category_id, amount, currency, spent_on, created_by, version)
SELECT (:prefix || lpad(g::text, 12, '0'))::uuid,
       'load-' || lpad((g % :campaigns)::text, 2, '0'),
       (:category_prefix || lpad((g % :categories)::text, 12, '0'))::uuid,
       1 + (g * 7919 % 100000) / 100.0,
       (CAST(:currencies AS text[]))[1 + g % cardinality(CAST(:currencies AS text[]))],
       CAST(:first_day AS date) + (g % :days),
       (:user_prefix || lpad((g % :users)::text, 12, '0'))::uuid,
       1
FROM generate_series(0, :count - 1) AS g
ON CONFLICT DO NOTHING
"""


async def main() -> None:
    url = get_database_url()
    host = make_url(url).host
    if host not in LOCAL_HOSTS:
        raise SystemExit(f"make seed-load is for a local database only, got {host!r}")
    engine = create_async_engine(url)
    try:
        async with engine.begin() as connection:
            users = await connection.execute(
                text(USERS_SQL), {"prefix": USER_PREFIX, "count": USERS}
            )
            categories = await connection.execute(
                text(CATEGORIES_SQL),
                {
                    "prefix": CATEGORY_PREFIX,
                    "user_prefix": USER_PREFIX,
                    "count": CATEGORIES,
                },
            )
            expenses = await connection.execute(
                text(EXPENSES_SQL),
                {
                    "prefix": EXPENSE_PREFIX,
                    "category_prefix": CATEGORY_PREFIX,
                    "user_prefix": USER_PREFIX,
                    "campaigns": CAMPAIGNS,
                    "categories": CATEGORIES,
                    "users": USERS,
                    "currencies": list(CURRENCIES),
                    "first_day": FIRST_DAY,
                    "days": DAYS,
                    "count": EXPENSES,
                },
            )
    finally:
        await engine.dispose()
    print(
        f"seed-load: inserted users={users.rowcount} categories={categories.rowcount} "
        f"expenses={expenses.rowcount}"
    )


if __name__ == "__main__":
    asyncio.run(main())
