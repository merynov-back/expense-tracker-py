import pytest
from fastapi.testclient import TestClient

from app.core.db import TransactionRunner, create_engine, create_sessionmaker

UNAVAILABLE_URL = "postgresql+asyncpg://expense:expense@127.0.0.1:1/expense_tracker"


def test_version_prefers_render_git_commit(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RENDER_GIT_COMMIT", "render-sha")
    monkeypatch.setenv("GIT_SHA", "git-sha")
    assert client.get("/version").json() == {"sha": "render-sha"}


def test_version_falls_back_to_git_sha(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("RENDER_GIT_COMMIT", raising=False)
    monkeypatch.setenv("GIT_SHA", "git-sha")
    assert client.get("/version").json() == {"sha": "git-sha"}


def test_version_is_unknown_without_env(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("RENDER_GIT_COMMIT", raising=False)
    monkeypatch.delenv("GIT_SHA", raising=False)
    response = client.get("/version")
    assert response.status_code == 200
    assert response.json() == {"sha": "unknown"}


def test_ready_when_database_is_available(client: TestClient) -> None:
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_not_ready_when_database_is_unavailable(client: TestClient) -> None:
    engine = create_engine(UNAVAILABLE_URL)
    app = client.app
    app.state.transaction_runner = TransactionRunner(  # type: ignore[attr-defined]
        create_sessionmaker(engine)
    )
    response = client.get("/ready")
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "SERVICE_UNAVAILABLE"
    assert error["message"] == "Database is unavailable"
