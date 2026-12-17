import pytest
from fastapi.testclient import TestClient

from app.main import create_app

UNAVAILABLE_URL = "postgresql+asyncpg://expense:expense@127.0.0.1:1/expense_tracker"


def test_startup_fails_when_database_is_unavailable() -> None:
    app = create_app(UNAVAILABLE_URL)
    with (
        pytest.raises(RuntimeError, match="Database is unavailable"),
        TestClient(app),
    ):
        pass
