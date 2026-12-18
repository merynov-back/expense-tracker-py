"""End-to-end scenarios over real HTTP against uvicorn."""

import httpx2

from tests.seed import (
    ADVERTISING_ID,
    CAMPAIGN,
    EVENTS_ID,
    MEMBER_EXPENSE_ID,
    MEMBER_ID,
    PRINT_ID,
)

MEMBER = {"X-User-Id": str(MEMBER_ID)}


def test_create_with_idempotency_key_and_repeat(http: httpx2.Client) -> None:
    body = {
        "campaign": "e2e-idempotency",
        "category_id": str(PRINT_ID),
        "amount": "12.50",
        "currency": "USD",
        "spent_on": "2026-03-10",
    }
    headers = {**MEMBER, "Idempotency-Key": "e2e-key"}

    first = http.post("/expenses", json=body, headers=headers)
    repeat = http.post("/expenses", json=body, headers=headers)

    assert first.status_code == repeat.status_code == 201
    assert repeat.json() == first.json()
    summary = http.get(
        "/expenses/summary",
        params={
            "campaign": "e2e-idempotency",
            "from": "2026-03-01",
            "to": "2026-03-31",
        },
        headers=MEMBER,
    )
    assert summary.json() == [
        {"category_id": str(PRINT_ID), "currency": "USD", "total": "12.50"}
    ]

    other_body = http.post(
        "/expenses", json={**body, "amount": "99.00"}, headers=headers
    )
    assert other_body.status_code == 409
    assert other_body.json()["error"]["code"] == "CONFLICT"


def test_patch_with_stale_version_is_conflict(http: httpx2.Client) -> None:
    url = f"/expenses/{MEMBER_EXPENSE_ID}"

    updated = http.patch(url, json={"version": 1, "note": "first"}, headers=MEMBER)
    stale = http.patch(url, json={"version": 1, "note": "second"}, headers=MEMBER)

    assert updated.status_code == 200
    assert updated.json()["version"] == 2
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "CONFLICT"


def test_summary_groups_by_category_and_currency(http: httpx2.Client) -> None:
    response = http.get(
        "/expenses/summary",
        params={"campaign": CAMPAIGN, "from": "2026-03-01", "to": "2026-03-31"},
        headers=MEMBER,
    )

    assert response.status_code == 200
    rows = {(r["category_id"], r["currency"]): r["total"] for r in response.json()}
    assert rows == {
        (str(ADVERTISING_ID), "USD"): "100.00",
        (str(ADVERTISING_ID), "EUR"): "50.50",
        (str(EVENTS_ID), "USD"): "200.00",
    }
