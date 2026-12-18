"""Unit tests for the transaction runner in app.core.db, without a database."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from types import SimpleNamespace, TracebackType
from typing import Any, Self

import pytest
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.core import db


class Orig(Exception):
    """Driver-level error carrying a SQLSTATE, as asyncpg errors do."""

    def __init__(self, sqlstate: object = None) -> None:
        super().__init__("driver error")
        self.sqlstate = sqlstate


def dbapi_error(sqlstate: object) -> DBAPIError:
    return DBAPIError("UPDATE expenses", None, Orig(sqlstate))


def connection_lost() -> ConnectionResetError:
    return ConnectionResetError("connection reset")


# _sqlstate


def test_sqlstate_without_orig_is_none() -> None:
    assert db._sqlstate(ValueError("boom")) is None


def test_sqlstate_from_orig() -> None:
    assert db._sqlstate(dbapi_error("40P01")) == "40P01"


def test_sqlstate_from_orig_cause() -> None:
    orig = Exception("adapted driver error")
    orig.__cause__ = Orig("40001")
    assert db._sqlstate(DBAPIError("SELECT 1", None, orig)) == "40001"


def test_sqlstate_prefers_orig_over_cause() -> None:
    orig = Orig("40P01")
    orig.__cause__ = Orig("40001")
    assert db._sqlstate(DBAPIError("SELECT 1", None, orig)) == "40P01"


def test_sqlstate_ignores_non_string_codes() -> None:
    orig = Orig(40001)
    orig.__cause__ = Orig(None)
    assert db._sqlstate(DBAPIError("SELECT 1", None, orig)) is None


# _is_retryable


@pytest.mark.parametrize(
    ("exc", "phase", "expected"),
    [
        (dbapi_error("40001"), "work", True),
        (dbapi_error("40P01"), "work", True),
        (dbapi_error("40001"), "commit", True),
        (dbapi_error("40P01"), "commit", True),
        (dbapi_error("23505"), "work", False),
        (dbapi_error("23505"), "commit", False),
        (connection_lost(), "work", True),
        (connection_lost(), "commit", False),
        (OperationalError("SELECT 1", None, Orig(None)), "work", True),
        (OperationalError("SELECT 1", None, Orig(None)), "commit", False),
        (ValueError("boom"), "work", False),
    ],
)
def test_is_retryable(exc: BaseException, phase: db.Phase, expected: bool) -> None:
    assert db._is_retryable(exc, phase) is expected


# TransactionRunner with a fake sessionmaker


class FakeTransaction:
    def __init__(self, session: "FakeSession") -> None:
        self._session = session

    async def __aenter__(self) -> None:
        self._session.events.append("begin")

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if exc_type is not None:
            self._session.events.append("rollback")
            return
        if self._session.commit_error is not None:
            self._session.events.append("commit failed")
            raise self._session.commit_error
        self._session.events.append("commit")


class FakeSession:
    def __init__(self, commit_error: BaseException | None) -> None:
        self.commit_error = commit_error
        self.events: list[str] = []
        self.statements: list[str] = []

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        self.events.append("close")

    def begin(self) -> FakeTransaction:
        return FakeTransaction(self)

    async def execute(self, statement: object) -> None:
        self.statements.append(str(statement))


class FakeSessionmaker:
    def __init__(self, commit_errors: list[BaseException | None] | None = None) -> None:
        self._commit_errors = list(commit_errors or [])
        self.sessions: list[FakeSession] = []

    def __call__(self) -> FakeSession:
        error = self._commit_errors.pop(0) if self._commit_errors else None
        session = FakeSession(error)
        self.sessions.append(session)
        return session


Work = Callable[[Any], Awaitable[str]]


def failing_work(*errors: BaseException) -> tuple[Work, list[Any]]:
    """Work that raises the given errors one per call, then returns "ok"."""
    calls: list[Any] = []

    async def work(session: Any) -> str:
        calls.append(session)
        if len(calls) <= len(errors):
            raise errors[len(calls) - 1]
        return "ok"

    return work, calls


def run(sessionmaker: FakeSessionmaker, work: Work, *, retry: bool) -> str:
    runner = db.TransactionRunner(sessionmaker)  # type: ignore[arg-type]
    return asyncio.run(runner.run(work, retry=retry))


@pytest.fixture
def jitter() -> list[float]:
    """Jitter factor returned by random.uniform; tests may change it."""
    return [1.0]


@pytest.fixture
def uniform_calls(
    monkeypatch: pytest.MonkeyPatch, jitter: list[float]
) -> list[tuple[float, float]]:
    calls: list[tuple[float, float]] = []

    def uniform(a: float, b: float) -> float:
        calls.append((a, b))
        return jitter[0]

    monkeypatch.setattr(db, "random", SimpleNamespace(uniform=uniform))
    return calls


@pytest.fixture
def sleeps(
    monkeypatch: pytest.MonkeyPatch, uniform_calls: list[tuple[float, float]]
) -> list[float]:
    delays: list[float] = []

    async def sleep(delay: float) -> None:
        delays.append(delay)

    monkeypatch.setattr(db, "asyncio", SimpleNamespace(sleep=sleep))
    return delays


def logs(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "app.core.db"]


@pytest.fixture(autouse=True)
def info_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.core.db")


def test_success_without_retry_commits_once(
    sleeps: list[float], caplog: pytest.LogCaptureFixture
) -> None:
    sessionmaker = FakeSessionmaker()
    work, calls = failing_work()
    assert run(sessionmaker, work, retry=False) == "ok"
    assert len(calls) == 1
    assert sessionmaker.sessions[0].events == ["begin", "commit", "close"]
    assert sleeps == []
    assert logs(caplog) == [
        "transaction attempt 1/1",
        "transaction begin",
        "transaction commit",
    ]


def test_success_with_retry_uses_one_attempt(sleeps: list[float]) -> None:
    sessionmaker = FakeSessionmaker()
    work, calls = failing_work()
    assert run(sessionmaker, work, retry=True) == "ok"
    assert len(calls) == 1
    assert sleeps == []


def test_deadlock_in_work_is_retried_after_backoff(
    sleeps: list[float],
    uniform_calls: list[tuple[float, float]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    sessionmaker = FakeSessionmaker()
    work, calls = failing_work(dbapi_error("40P01"))
    assert run(sessionmaker, work, retry=True) == "ok"
    assert len(calls) == 2
    assert calls == sessionmaker.sessions
    assert sessionmaker.sessions[0].events == ["begin", "rollback", "close"]
    assert sessionmaker.sessions[1].events == ["begin", "commit", "close"]
    assert sleeps == [0.05]
    assert uniform_calls == [(0.5, 1.5)]
    assert logs(caplog) == [
        "transaction attempt 1/3",
        "transaction begin",
        "transaction rollback (DBAPIError, sqlstate=40P01)",
        (
            "transaction attempt 1/3 failed (DBAPIError, sqlstate=40P01, phase=work); "
            "retrying in 50 ms"
        ),
        "transaction attempt 2/3",
        "transaction begin",
        "transaction commit",
    ]


def test_backoff_is_multiplied_by_jitter(
    sleeps: list[float], jitter: list[float]
) -> None:
    jitter[0] = 1.5
    work, _ = failing_work(dbapi_error("40001"), dbapi_error("40001"))
    assert run(FakeSessionmaker(), work, retry=True) == "ok"
    assert sleeps == pytest.approx([0.075, 0.15])


def test_retryable_error_on_every_attempt_is_raised_after_max_attempts(
    sleeps: list[float], uniform_calls: list[tuple[float, float]]
) -> None:
    error = dbapi_error("40001")
    work, calls = failing_work(error, error, error, error)
    with pytest.raises(DBAPIError) as raised:
        run(FakeSessionmaker(), work, retry=True)
    assert raised.value is error
    assert len(calls) == db.MAX_ATTEMPTS == 3
    assert sleeps == [0.05, 0.1]
    assert uniform_calls == [(0.5, 1.5), (0.5, 1.5)]


def test_retryable_error_without_retry_is_raised_at_once(sleeps: list[float]) -> None:
    work, calls = failing_work(dbapi_error("40P01"))
    with pytest.raises(DBAPIError):
        run(FakeSessionmaker(), work, retry=False)
    assert len(calls) == 1
    assert sleeps == []


def test_run_without_retry_argument_makes_one_attempt(sleeps: list[float]) -> None:
    runner = db.TransactionRunner(FakeSessionmaker())  # type: ignore[arg-type]
    work, calls = failing_work(dbapi_error("40P01"))
    with pytest.raises(DBAPIError):
        asyncio.run(runner.run(work))
    assert len(calls) == 1
    assert sleeps == []


def test_non_retryable_error_is_not_retried(sleeps: list[float]) -> None:
    work, calls = failing_work(ValueError("bad input"))
    with pytest.raises(ValueError, match="bad input"):
        run(FakeSessionmaker(), work, retry=True)
    assert len(calls) == 1
    assert sleeps == []


def test_connection_lost_in_work_is_retried(sleeps: list[float]) -> None:
    work, calls = failing_work(connection_lost())
    assert run(FakeSessionmaker(), work, retry=True) == "ok"
    assert len(calls) == 2
    assert sleeps == [0.05]


def test_connection_lost_on_commit_is_not_retried(
    sleeps: list[float], caplog: pytest.LogCaptureFixture
) -> None:
    sessionmaker = FakeSessionmaker([connection_lost()])
    work, calls = failing_work()
    with pytest.raises(ConnectionResetError):
        run(sessionmaker, work, retry=True)
    assert len(calls) == 1
    assert sleeps == []
    assert sessionmaker.sessions[0].events == ["begin", "commit failed", "close"]
    assert "transaction commit failed, outcome unknown (ConnectionResetError)" in logs(
        caplog
    )
    assert not any(m.startswith("transaction rollback") for m in logs(caplog))


def test_deadlock_on_commit_is_retried(
    sleeps: list[float], caplog: pytest.LogCaptureFixture
) -> None:
    sessionmaker = FakeSessionmaker([dbapi_error("40P01")])
    work, calls = failing_work()
    assert run(sessionmaker, work, retry=True) == "ok"
    assert len(calls) == 2
    assert sleeps == [0.05]
    assert "transaction rollback (DBAPIError, sqlstate=40P01)" in logs(caplog)
    assert (
        "transaction attempt 1/3 failed (DBAPIError, sqlstate=40P01, phase=commit); "
        "retrying in 50 ms"
    ) in logs(caplog)


def test_loop_without_attempts_is_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(db, "MAX_ATTEMPTS", 0)
    work, calls = failing_work()
    with pytest.raises(AssertionError, match="unreachable"):
        run(FakeSessionmaker(), work, retry=True)
    assert calls == []


# Engine, startup check and dependency


class FakeConnection:
    def __init__(self, statements: list[str]) -> None:
        self._statements = statements

    async def scalar(self, statement: object) -> str:
        self._statements.append(str(statement))
        return "2026-12-18 00:00:00+00:00"


class FakeConnect:
    def __init__(self, error: BaseException | None, statements: list[str]) -> None:
        self._error = error
        self._statements = statements

    async def __aenter__(self) -> FakeConnection:
        if self._error is not None:
            raise self._error
        return FakeConnection(self._statements)

    async def __aexit__(self, *args: object) -> None:
        return None


class FakeEngine:
    def __init__(self, error: BaseException | None = None) -> None:
        self._error = error
        self.statements: list[str] = []

    def connect(self) -> FakeConnect:
        return FakeConnect(self._error, self.statements)


def test_check_database_passes_when_select_now_works(
    caplog: pytest.LogCaptureFixture,
) -> None:
    engine = FakeEngine()
    asyncio.run(db.check_database(engine))  # type: ignore[arg-type]
    assert engine.statements == ["SELECT now()"]
    assert "database is available, now()=2026-12-18 00:00:00+00:00" in logs(caplog)


def test_check_database_raises_when_database_is_unavailable(
    caplog: pytest.LogCaptureFixture,
) -> None:
    error = ConnectionRefusedError("refused")
    with pytest.raises(RuntimeError, match="^Database is unavailable$") as raised:
        asyncio.run(db.check_database(FakeEngine(error)))  # type: ignore[arg-type]
    assert raised.value.__cause__ is error
    assert logs(caplog) == ["database is unavailable: refused"]


def test_create_engine_and_sessionmaker_do_not_connect() -> None:
    engine = db.create_engine("postgresql+asyncpg://user:pass@127.0.0.1:1/none")
    assert isinstance(engine, AsyncEngine)
    sessionmaker = db.create_sessionmaker(engine)
    assert isinstance(sessionmaker, async_sessionmaker)
    assert sessionmaker.kw["bind"] is engine
    assert sessionmaker.kw["expire_on_commit"] is False
    asyncio.run(engine.dispose())


def test_get_transaction_runner_returns_app_runner() -> None:
    runner = db.TransactionRunner(FakeSessionmaker())  # type: ignore[arg-type]
    request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(transaction_runner=runner))
    )
    assert db.get_transaction_runner(request) is runner  # type: ignore[arg-type]


# Readiness


def test_database_is_ready_after_select_1(caplog: pytest.LogCaptureFixture) -> None:
    sessionmaker = FakeSessionmaker()
    runner = db.TransactionRunner(sessionmaker)  # type: ignore[arg-type]
    assert asyncio.run(db.is_database_ready(runner)) is True
    assert sessionmaker.sessions[0].statements == ["SELECT 1"]
    assert sessionmaker.sessions[0].events == ["begin", "commit", "close"]
    assert "database is not ready" not in " ".join(logs(caplog))


def test_database_is_not_ready_when_select_1_fails(
    caplog: pytest.LogCaptureFixture,
) -> None:
    sessionmaker = FakeSessionmaker([ConnectionRefusedError("refused")])
    runner = db.TransactionRunner(sessionmaker)  # type: ignore[arg-type]
    assert asyncio.run(db.is_database_ready(runner)) is False
    assert len(sessionmaker.sessions) == 1
    assert logs(caplog)[-1] == "database is not ready (ConnectionRefusedError)"
