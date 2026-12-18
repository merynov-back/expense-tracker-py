# Campaign Expense Tracker API

## Ідея

Трекер витрат для команди, де фіксуються витрати за кампаніями та категоріями й дивляться зведення. Учасники ведуть свої витрати, а адміни керують категоріями, доступами та загальною картиною.

## Стек

Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async), PostgreSQL, Alembic, pytest — [adr/0001-python-fastapi-stack.md](adr/0001-python-fastapi-stack.md).

## Документи

- [spec.md](spec.md)
- [docs/er.md](docs/er.md)
- [standards/](standards/)

## Локальний запуск

```sh
uv sync
make hooks
make check
```
