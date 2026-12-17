# 0001. Стек бекенду: Python + FastAPI

## Status

Accepted

## Context

Потрібен стек для бекенду трекінгу витрат кампаній (модулі `users`, `categories`, `expenses`).

## Decision Drivers

- Сувора типізація схем.
- Зручні агрегати та транзакції.
- Мій робочий стек: знайомий стек, Python — моя основна мова та інструменти.

## Considered Options

### 1. Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2 (async) + PostgreSQL + Alembic + pytest

- ➕ Сувора типізація схем (Pydantic v2).
- ➕ Зручні агрегати та транзакції (SQLAlchemy 2 + PostgreSQL).
- ➕ Знайомий стек, основна мова та інструменти.

### 2. Node.js + Fastify

- ➕ Орієнтир курсу.
- ➕ Добре підходить для легкого I/O на JS/TS.
- ➖ Для логіки та роботи з даними надаю перевагу Python.

## Decision

Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async), PostgreSQL, Alembic, pytest.
Межі модулів закриваємо через `spec.md` та `import-linter`.

## Consequences

- Жорстка типізація.
- Перевірки перед commit / push.
- Для тестів потрібен запущений PostgreSQL на порту `5435` (порти `5432`–`5434` на машині зайняті).
