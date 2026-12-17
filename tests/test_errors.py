from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.errors import ServiceUnavailableError
from app.main import create_app
from tests.seed import CAMPAIGN, MEMBER_ID, PRINT_ID

MEMBER = {"X-User-Id": str(MEMBER_ID)}


def assert_error(response_json: dict[str, object], code: str) -> None:
    assert set(response_json) == {"error"}
    error = response_json["error"]
    assert isinstance(error, dict)
    assert set(error) == {"code", "message", "details"}
    assert error["code"] == code


def test_400_malformed_json(client: TestClient) -> None:
    response = client.post(
        "/expenses",
        content=b"{not json",
        headers={**MEMBER, "Content-Type": "application/json"},
    )
    assert response.status_code == 400
    assert_error(response.json(), "BAD_REQUEST")


def test_401_missing_credentials(client: TestClient) -> None:
    response = client.delete(f"/expenses/{uuid4()}")
    assert response.status_code == 401
    assert_error(response.json(), "UNAUTHORIZED")


def test_401_unknown_user(client: TestClient) -> None:
    response = client.delete(f"/expenses/{uuid4()}", headers={"X-User-Id": "x"})
    assert response.status_code == 401
    response = client.delete(
        f"/expenses/{uuid4()}", headers={"X-User-Id": str(uuid4())}
    )
    assert response.status_code == 401
    assert_error(response.json(), "UNAUTHORIZED")


def test_404_unknown_route(client: TestClient) -> None:
    response = client.get("/unknown")
    assert response.status_code == 404
    assert_error(response.json(), "NOT_FOUND")


@pytest.mark.parametrize(
    ("field", "value"),
    [("amount", "0"), ("amount", "-5.00"), ("currency", "usd"), ("currency", "US")],
)
def test_422_invalid_fields(client: TestClient, field: str, value: str) -> None:
    payload = {
        "campaign": CAMPAIGN,
        "category_id": str(PRINT_ID),
        "amount": "10.00",
        "currency": "USD",
        "spent_on": "2026-03-10",
        field: value,
    }
    response = client.post("/expenses", json=payload, headers=MEMBER)
    assert response.status_code == 422
    assert_error(response.json(), "VALIDATION_ERROR")
    assert response.json()["error"]["details"]


def test_500_and_503_go_through_global_handler() -> None:
    app = create_app()

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret internal detail")

    @app.get("/db-down")
    async def db_down() -> None:
        raise ServiceUnavailableError("Database is unavailable")

    @app.get("/db-connection-lost")
    async def db_connection_lost() -> None:
        raise ConnectionRefusedError("connection refused")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/boom")
        assert response.status_code == 500
        assert_error(response.json(), "INTERNAL_ERROR")
        assert "secret" not in response.text

        for path in ("/db-down", "/db-connection-lost"):
            response = client.get(path)
            assert response.status_code == 503
            assert_error(response.json(), "SERVICE_UNAVAILABLE")
