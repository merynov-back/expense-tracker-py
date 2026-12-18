import asyncio
import logging
from typing import Any
from uuid import UUID

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.categories.repository import CategoriesRepository
from app.categories.service import CategoriesService
from app.core.config import get_database_url
from app.expenses.models import Expense
from app.expenses.repository import ExpensesRepository
from app.main import create_app
from tests.seed import ADMIN_ID, MEMBER_EXPENSE_ID, MEMBER_ID, PRINT_ID


def as_user(user_id: UUID, key: str | None = None) -> dict[str, str]:
    headers = {"X-User-Id": str(user_id)}
    if key is not None:
        headers["Idempotency-Key"] = key
    return headers


def payload(campaign: str, amount: str = "10.00") -> dict[str, str]:
    return {
        "campaign": campaign,
        "category_id": str(PRINT_ID),
        "amount": amount,
        "currency": "USD",
        "spent_on": "2026-03-10",
    }


def count_expenses(campaign: str) -> int:
    async def count() -> int:
        engine = create_async_engine(get_database_url())
        async with AsyncSession(engine) as session:
            total = await session.scalar(
                select(func.count()).where(Expense.campaign == campaign)
            )
        await engine.dispose()
        return int(total or 0)

    return asyncio.run(count())


def attempts(records: list[logging.LogRecord]) -> list[tuple[str, str]]:
    """(message, business_process_id) of transaction attempts with retry=True."""
    return [
        (r.getMessage(), r.business_process_id)
        for r in records
        if r.name == "app.core.db"
        and r.getMessage().startswith("transaction attempt")
        and r.getMessage().endswith("/3")
    ]


class FakeDeadlock(Exception):
    sqlstate = "40P01"


# Idempotency-Key


def test_same_key_same_body_returns_stored_response(client: TestClient) -> None:
    headers = as_user(MEMBER_ID, key="key-1")
    first = client.post("/expenses", json=payload("idem-same"), headers=headers)
    second = client.post("/expenses", json=payload("idem-same"), headers=headers)
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    assert count_expenses("idem-same") == 1


def test_same_key_different_body_is_conflict(client: TestClient) -> None:
    headers = as_user(MEMBER_ID, key="key-2")
    first = client.post("/expenses", json=payload("idem-diff"), headers=headers)
    assert first.status_code == 201
    second = client.post(
        "/expenses", json=payload("idem-diff", amount="99.00"), headers=headers
    )
    assert second.status_code == 409
    assert set(second.json()["error"]) == {"code", "message", "details"}
    assert second.json()["error"]["code"] == "CONFLICT"
    assert count_expenses("idem-diff") == 1


def test_without_key_creates_two_records(client: TestClient) -> None:
    first = client.post("/expenses", json=payload("no-key"), headers=as_user(MEMBER_ID))
    second = client.post(
        "/expenses", json=payload("no-key"), headers=as_user(MEMBER_ID)
    )
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert count_expenses("no-key") == 2


def test_parallel_requests_with_same_key_create_one_record(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = CategoriesService.ensure_active

    async def slow_ensure_active(
        self: CategoriesService, session: AsyncSession, category_id: UUID
    ) -> None:
        await original(self, session, category_id)
        # Keep the first transaction open while the second one claims the key.
        await asyncio.sleep(0.3)

    monkeypatch.setattr(CategoriesService, "ensure_active", slow_ensure_active)

    async def send_two() -> list[Any]:
        app = create_app()
        transport = httpx2.ASGITransport(app=app)
        async with (
            app.router.lifespan_context(app),
            httpx2.AsyncClient(transport=transport, base_url="http://test") as http,
        ):
            requests = [
                http.post(
                    "/expenses",
                    json=payload("idem-parallel"),
                    headers=as_user(MEMBER_ID, key="key-parallel"),
                )
                for _ in range(2)
            ]
            return list(await asyncio.gather(*requests))

    first, second = asyncio.run(send_two())
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    assert count_expenses("idem-parallel") == 1


# Retries


def test_deadlock_on_first_attempt_is_retried(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    original = ExpensesRepository.update
    calls = {"count": 0}

    async def update_with_deadlock(
        self: ExpensesRepository,
        expense_id: UUID,
        version: int,
        changes: dict[str, Any],
    ) -> Expense | None:
        calls["count"] += 1
        if calls["count"] == 1:
            raise DBAPIError("UPDATE expenses", None, FakeDeadlock())
        return await original(self, expense_id, version, changes)

    monkeypatch.setattr(ExpensesRepository, "update", update_with_deadlock)
    caplog.set_level(logging.INFO, logger="app")

    response = client.patch(
        f"/expenses/{MEMBER_EXPENSE_ID}",
        json={"version": 1, "note": "after deadlock"},
        headers=as_user(MEMBER_ID),
    )
    assert response.status_code == 200
    assert response.json()["version"] == 2

    logged = attempts(caplog.records)
    assert [message for message, _ in logged] == [
        "transaction attempt 1/3",
        "transaction attempt 2/3",
    ]
    assert len({bp_id for _, bp_id in logged}) == 1
    assert logged[0][1] != "-"


def test_connection_lost_on_all_attempts_returns_503(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def connection_lost(self: ExpensesRepository, *args: object) -> None:
        raise ConnectionResetError("connection lost")

    monkeypatch.setattr(ExpensesRepository, "summary", connection_lost)
    caplog.set_level(logging.INFO, logger="app")

    response = client.get(
        "/expenses/summary",
        params={"campaign": "spring-2026", "from": "2026-03-01", "to": "2026-03-31"},
        headers=as_user(MEMBER_ID),
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert len(attempts(caplog.records)) == 3


def test_operation_without_retry_is_not_repeated(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    calls = {"count": 0}

    async def connection_lost(self: CategoriesRepository, category_id: UUID) -> bool:
        calls["count"] += 1
        raise ConnectionResetError("connection lost")

    monkeypatch.setattr(CategoriesRepository, "has_expenses", connection_lost)
    caplog.set_level(logging.INFO, logger="app")

    # DELETE /categories/{id} runs with retry=False.
    response = client.delete(f"/categories/{PRINT_ID}", headers=as_user(ADMIN_ID))
    assert response.status_code == 503
    assert calls["count"] == 1
    assert attempts(caplog.records) == []
