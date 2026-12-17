from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.categories.repository import CategoriesRepository
from app.core.config import get_database_url
from tests.seed import (
    ADMIN_ID,
    ADVERTISING_ID,
    CAMPAIGN,
    EVENTS_ID,
    MEMBER_EXPENSE_ID,
    MEMBER_ID,
    OTHER_MEMBER_EXPENSE_ID,
    OTHER_MEMBER_ID,
    PRINT_ID,
)


def as_user(user_id: UUID) -> dict[str, str]:
    return {"X-User-Id": str(user_id)}


NEW_EXPENSE = {
    "campaign": CAMPAIGN,
    "category_id": str(PRINT_ID),
    "amount": "10.00",
    "currency": "USD",
    "spent_on": "2026-03-10",
}


def error_code(response_json: dict[str, dict[str, str]]) -> str:
    return response_json["error"]["code"]


# 1. Create expense


def test_create_expense(client: TestClient) -> None:
    response = client.post("/expenses", json=NEW_EXPENSE, headers=as_user(MEMBER_ID))
    assert response.status_code == 201
    body = response.json()
    assert body["version"] == 1
    assert body["created_by"] == str(MEMBER_ID)


def test_create_expense_in_unknown_category(client: TestClient) -> None:
    payload = {**NEW_EXPENSE, "category_id": str(uuid4())}
    response = client.post("/expenses", json=payload, headers=as_user(MEMBER_ID))
    assert response.status_code == 422
    assert error_code(response.json()) == "VALIDATION_ERROR"


# 2. PATCH expense with version


def test_patch_changes_only_passed_fields(client: TestClient) -> None:
    url = f"/expenses/{MEMBER_EXPENSE_ID}"
    before = client.patch(url, json={"version": 1}, headers=as_user(MEMBER_ID))
    assert before.status_code == 200
    before_body = before.json()

    response = client.patch(
        url, json={"version": 2, "amount": "120.00"}, headers=as_user(MEMBER_ID)
    )
    assert response.status_code == 200
    body = response.json()
    assert body["amount"] == "120.00"
    assert body["version"] == 3
    assert body["updated_at"] > before_body["updated_at"]
    unchanged = {"amount", "version", "updated_at"}
    assert {k: v for k, v in body.items() if k not in unchanged} == {
        k: v for k, v in before_body.items() if k not in unchanged
    }


def test_patch_expense_stale_version(client: TestClient) -> None:
    url = f"/expenses/{MEMBER_EXPENSE_ID}"
    first = client.patch(url, json={"version": 1}, headers=as_user(MEMBER_ID))
    assert first.status_code == 200
    stale = client.patch(url, json={"version": 1}, headers=as_user(MEMBER_ID))
    assert stale.status_code == 409
    assert error_code(stale.json()) == "CONFLICT"


def test_patch_foreign_expense_by_member(client: TestClient) -> None:
    response = client.patch(
        f"/expenses/{OTHER_MEMBER_EXPENSE_ID}",
        json={"version": 1},
        headers=as_user(MEMBER_ID),
    )
    assert response.status_code == 403
    assert error_code(response.json()) == "FORBIDDEN"


def test_patch_foreign_expense_by_admin(client: TestClient) -> None:
    response = client.patch(
        f"/expenses/{OTHER_MEMBER_EXPENSE_ID}",
        json={"version": 1, "note": "checked"},
        headers=as_user(ADMIN_ID),
    )
    assert response.status_code == 200
    assert response.json()["note"] == "checked"


def test_patch_unknown_expense(client: TestClient) -> None:
    response = client.patch(
        f"/expenses/{uuid4()}", json={"version": 1}, headers=as_user(MEMBER_ID)
    )
    assert response.status_code == 404
    assert error_code(response.json()) == "NOT_FOUND"


def test_patch_without_version(client: TestClient) -> None:
    response = client.patch(
        f"/expenses/{MEMBER_EXPENSE_ID}",
        json={"amount": "1.00"},
        headers=as_user(MEMBER_ID),
    )
    assert response.status_code == 422


def test_patch_invalid_amount(client: TestClient) -> None:
    response = client.patch(
        f"/expenses/{MEMBER_EXPENSE_ID}",
        json={"version": 1, "amount": "0"},
        headers=as_user(MEMBER_ID),
    )
    assert response.status_code == 422
    assert error_code(response.json()) == "VALIDATION_ERROR"


def test_patch_category_to_archived_or_unknown(client: TestClient) -> None:
    archived = client.post(f"/categories/{PRINT_ID}/archive", headers=as_user(ADMIN_ID))
    assert archived.status_code == 200
    url = f"/expenses/{MEMBER_EXPENSE_ID}"

    for category_id in (PRINT_ID, uuid4()):
        response = client.patch(
            url,
            json={"version": 1, "category_id": str(category_id)},
            headers=as_user(MEMBER_ID),
        )
        assert response.status_code == 422
        assert error_code(response.json()) == "VALIDATION_ERROR"

    moved = client.patch(
        url,
        json={"version": 1, "category_id": str(EVENTS_ID)},
        headers=as_user(MEMBER_ID),
    )
    assert moved.status_code == 200
    assert moved.json()["category_id"] == str(EVENTS_ID)


def test_patch_null_for_not_null_column(client: TestClient) -> None:
    response = client.patch(
        f"/expenses/{MEMBER_EXPENSE_ID}",
        json={"version": 1, "currency": None},
        headers=as_user(MEMBER_ID),
    )
    assert response.status_code == 422
    assert error_code(response.json()) == "VALIDATION_ERROR"


# 3. Delete expense


def test_delete_expense(client: TestClient) -> None:
    url = f"/expenses/{MEMBER_EXPENSE_ID}"
    assert client.delete(url, headers=as_user(MEMBER_ID)).status_code == 204
    assert client.delete(url, headers=as_user(MEMBER_ID)).status_code == 404


def test_delete_foreign_expense_by_member(client: TestClient) -> None:
    response = client.delete(
        f"/expenses/{OTHER_MEMBER_EXPENSE_ID}", headers=as_user(MEMBER_ID)
    )
    assert response.status_code == 403


# 4. Archive category


def test_archive_category(client: TestClient) -> None:
    response = client.post(
        f"/categories/{ADVERTISING_ID}/archive", headers=as_user(ADMIN_ID)
    )
    assert response.status_code == 200
    assert response.json()["is_archived"] is True

    payload = {**NEW_EXPENSE, "category_id": str(ADVERTISING_ID)}
    created = client.post("/expenses", json=payload, headers=as_user(MEMBER_ID))
    assert created.status_code == 422

    summary = client.get(
        "/expenses/summary",
        params={"campaign": CAMPAIGN, "from": "2026-03-01", "to": "2026-03-31"},
        headers=as_user(MEMBER_ID),
    )
    categories = {row["category_id"] for row in summary.json()}
    assert str(ADVERTISING_ID) in categories


def test_archive_category_by_member(client: TestClient) -> None:
    response = client.post(
        f"/categories/{ADVERTISING_ID}/archive", headers=as_user(MEMBER_ID)
    )
    assert response.status_code == 403


def test_archive_unknown_category(client: TestClient) -> None:
    response = client.post(f"/categories/{uuid4()}/archive", headers=as_user(ADMIN_ID))
    assert response.status_code == 404


# 5. Delete category


def test_delete_category_without_expenses(client: TestClient) -> None:
    response = client.delete(f"/categories/{PRINT_ID}", headers=as_user(ADMIN_ID))
    assert response.status_code == 204


def test_delete_category_with_expenses(client: TestClient) -> None:
    response = client.delete(f"/categories/{EVENTS_ID}", headers=as_user(ADMIN_ID))
    assert response.status_code == 409
    assert error_code(response.json()) == "CONFLICT"


def test_delete_category_by_member(client: TestClient) -> None:
    response = client.delete(f"/categories/{PRINT_ID}", headers=as_user(MEMBER_ID))
    assert response.status_code == 403


def test_delete_unknown_category(client: TestClient) -> None:
    response = client.delete(f"/categories/{uuid4()}", headers=as_user(ADMIN_ID))
    assert response.status_code == 404


def test_delete_category_after_expense_added(client: TestClient) -> None:
    payload = {**NEW_EXPENSE, "category_id": str(PRINT_ID)}
    created = client.post("/expenses", json=payload, headers=as_user(MEMBER_ID))
    assert created.status_code == 201

    response = client.delete(f"/categories/{PRINT_ID}", headers=as_user(ADMIN_ID))
    assert response.status_code == 409
    assert error_code(response.json()) == "CONFLICT"


async def _insert_expense_concurrently(category_id: UUID) -> None:
    """Another transaction commits an expense into the category."""
    engine = create_async_engine(get_database_url())
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "INSERT INTO expenses "
                "(id, campaign, category_id, amount, currency, spent_on, created_by) "
                "VALUES (:id, :campaign, :category_id, 1, 'USD', '2026-03-10', "
                ":created_by)"
            ),
            {
                "id": uuid4(),
                "campaign": CAMPAIGN,
                "category_id": category_id,
                "created_by": MEMBER_ID,
            },
        )
    await engine.dispose()


def test_delete_category_race_is_stopped_by_fk_restrict(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    original_has_expenses = CategoriesRepository.has_expenses

    async def has_expenses_then_race(
        self: CategoriesRepository, category_id: UUID
    ) -> bool:
        result = await original_has_expenses(self, category_id)
        await _insert_expense_concurrently(category_id)
        return result

    monkeypatch.setattr(CategoriesRepository, "has_expenses", has_expenses_then_race)

    response = client.delete(f"/categories/{PRINT_ID}", headers=as_user(ADMIN_ID))
    assert response.status_code == 409
    assert error_code(response.json()) == "CONFLICT"

    monkeypatch.undo()
    still_exists = client.post(
        f"/categories/{PRINT_ID}/archive", headers=as_user(ADMIN_ID)
    )
    assert still_exists.status_code == 200


# 6. Deactivate user


def test_deactivate_user(client: TestClient) -> None:
    response = client.post(
        f"/users/{OTHER_MEMBER_ID}/deactivate", headers=as_user(ADMIN_ID)
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    blocked = client.get(
        "/expenses/summary",
        params={"campaign": CAMPAIGN, "from": "2026-03-01", "to": "2026-03-31"},
        headers=as_user(OTHER_MEMBER_ID),
    )
    assert blocked.status_code == 403

    summary = client.get(
        "/expenses/summary",
        params={"campaign": CAMPAIGN, "from": "2026-03-01", "to": "2026-03-31"},
        headers=as_user(ADMIN_ID),
    )
    categories = {row["category_id"] for row in summary.json()}
    assert str(EVENTS_ID) in categories


def test_deactivate_user_by_member(client: TestClient) -> None:
    response = client.post(
        f"/users/{OTHER_MEMBER_ID}/deactivate", headers=as_user(MEMBER_ID)
    )
    assert response.status_code == 403


def test_deactivate_unknown_user(client: TestClient) -> None:
    response = client.post(f"/users/{uuid4()}/deactivate", headers=as_user(ADMIN_ID))
    assert response.status_code == 404


# 7. Summary without currency conversion


def test_summary_groups_by_category_and_currency(client: TestClient) -> None:
    response = client.get(
        "/expenses/summary",
        params={"campaign": CAMPAIGN, "from": "2026-03-01", "to": "2026-03-31"},
        headers=as_user(MEMBER_ID),
    )
    assert response.status_code == 200
    rows = {(r["category_id"], r["currency"]): r["total"] for r in response.json()}
    assert rows == {
        (str(ADVERTISING_ID), "USD"): "100.00",
        (str(ADVERTISING_ID), "EUR"): "50.50",
        (str(EVENTS_ID), "USD"): "200.00",
    }


def test_summary_respects_date_range(client: TestClient) -> None:
    response = client.get(
        "/expenses/summary",
        params={"campaign": CAMPAIGN, "from": "2026-03-01", "to": "2026-03-01"},
        headers=as_user(MEMBER_ID),
    )
    assert response.json() == [
        {"category_id": str(ADVERTISING_ID), "currency": "USD", "total": "100.00"}
    ]
