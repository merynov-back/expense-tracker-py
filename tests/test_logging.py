import logging

import pytest
from fastapi.testclient import TestClient

from tests.seed import MEMBER_EXPENSE_ID, MEMBER_ID


def ids_by_logger(records: list[logging.LogRecord]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    for record in records:
        if record.name.startswith("app."):
            result.setdefault(record.name, set()).add(record.business_process_id)
    return result


def test_business_process_id_on_all_levels(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="app")
    response = client.patch(
        f"/expenses/{MEMBER_EXPENSE_ID}",
        json={"version": 1},
        headers={"X-User-Id": str(MEMBER_ID)},
    )
    assert response.status_code == 200

    by_logger = ids_by_logger(caplog.records)
    for level in (
        "app.core.middleware",
        "app.expenses.router",
        "app.expenses.service",
        "app.expenses.repository",
        "app.users.repository",
    ):
        assert level in by_logger

    all_ids = set().union(*by_logger.values())
    assert len(all_ids) == 1
    assert all_ids != {"-"}


def test_business_process_id_differs_between_requests(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="app")
    headers = {"X-User-Id": str(MEMBER_ID)}
    url = f"/expenses/{MEMBER_EXPENSE_ID}"
    client.patch(url, json={"version": 1}, headers=headers)
    first = {r.business_process_id for r in caplog.records}
    caplog.clear()
    client.patch(url, json={"version": 2}, headers=headers)
    second = {r.business_process_id for r in caplog.records}
    assert len(first) == len(second) == 1
    assert first != second


def test_transaction_and_operation_logs_share_business_process_id(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="app")
    response = client.patch(
        f"/expenses/{MEMBER_EXPENSE_ID}",
        json={"version": 1},
        headers={"X-User-Id": str(MEMBER_ID)},
    )
    assert response.status_code == 200

    messages = [r.getMessage() for r in caplog.records]
    assert "transaction begin" in messages
    assert f"update expense {MEMBER_EXPENSE_ID}: 1 row(s) affected" in messages
    assert "transaction commit" in messages
    assert len({r.business_process_id for r in caplog.records}) == 1
