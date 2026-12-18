# Профіль сервера під навантаженням

`/version`: `e3839e43d691042b8d28add8fdbdcfb7d4e094f4`. Згенеровано `make profile`.

## Параметри

- Один прогін `make load`: 20 користувачів, spawn rate 20/с, 60 с, свіжа копія `expense_tracker_load`.
- pyinstrument у процесі uvicorn на весь час роботи, інтервал 1 мс, `async_mode=disabled` (головний потік).
- Час у селекторі (`selectors.select`) = event loop чекає на сокети (відповіді БД або нові запити locust).
- Час БД: `pg_stat_database.active_time` бази після прогону (виконання SQL на сервері БД, сума по з'єднаннях).

## Затримки під профайлером

| Ендпоінт | Запитів | p50 | p95 | p99 | rps |
|----------|---------|-----|-----|-----|-----|
| GET /expenses/summary | 3303 | 10 | 22 | 64 | 55.3 |
| GET /ready | 293 | 4 | 12 | 35 | 4.9 |
| PATCH /expenses/{id} | 584 | 12 | 24 | 62 | 9.8 |
| POST /expenses | 1381 | 15 | 28 | 66 | 23.1 |
| Aggregated | 5561 | 11 | 24 | 63 | 93.0 |

## CPU проти очікування

| Показник | Значення |
|----------|----------|
| Тривалість сесії профайлера, с | 60.58 |
| CPU процесу за pyinstrument, с | 24.41 |
| Виконання коду (поза селектором), с | 21.53 (35.5%) |
| Очікування в селекторі, с | 39.05 (64.5%) |
| Запитів | 5561 |
| Середня затримка запиту (locust), мс | 13.29 |
| Виконання коду на запит, мс | 3.87 |
| Час БД (`active_time`), с | 6.35 |
| Час БД на запит, мс | 1.14 |
| Комітів / відкатів | 10910 / 2 |
| Комітів на запит | 1.96 |

## Топ функцій застосунку за сумарним часом

Частка від часу виконання коду (21.53 с).

| Функція | Файл | с | Частка |
|---------|------|---|--------|
| `__call__` | `app/core/middleware.py:17` | 13.67 | 63.5% |
| `run` | `app/core/db.py:79` | 5.75 | 26.7% |
| `get_current_user` | `app/users/service.py:57` | 2.46 | 11.4% |
| `authenticate` | `app/users/service.py:28` | 2.44 | 11.3% |
| `get_summary` | `app/expenses/router.py:42` | 1.96 | 9.1% |
| `summary` | `app/expenses/service.py:95` | 1.83 | 8.5% |
| `create_expense` | `app/expenses/router.py:28` | 1.67 | 7.8% |
| `create` | `app/expenses/service.py:35` | 1.59 | 7.4% |
| `work` | `app/expenses/service.py:43` | 1.25 | 5.8% |
| `work` | `app/expenses/service.py:100` | 1.09 | 5.1% |
| `summary` | `app/expenses/repository.py:61` | 1.05 | 4.9% |
| `work` | `app/users/service.py:31` | 1.00 | 4.6% |
| `get` | `app/users/repository.py:16` | 0.96 | 4.5% |
| `update_expense` | `app/expenses/router.py:54` | 0.48 | 2.2% |
| `update` | `app/expenses/service.py:61` | 0.46 | 2.1% |

## Топ функцій за власним часом

Частка від тривалості сесії (60.58 с).

| Функція | Файл | с | Частка |
|---------|------|---|--------|
| `kqueue.control` | `<built-in>:0` | 38.82 | 64.1% |
| `solve_dependencies` | `fastapi/dependencies/utils.py:690` | 0.54 | 0.9% |
| `_run_once` | `asyncio/base_events.py:1922` | 0.38 | 0.6% |
| `socket.recv` | `<built-in>:0` | 0.37 | 0.6% |
| `socket.send` | `<built-in>:0` | 0.36 | 0.6% |
| `isinstance` | `<built-in>:0` | 0.31 | 0.5% |
| `__init__` | `logging/__init__.py:298` | 0.30 | 0.5% |
| `_generate_cache_key` | `sqlalchemy/sql/cache_key.py:209` | 0.29 | 0.5% |
| `__call__` | `starlette/routing.py:679` | 0.28 | 0.5% |
| `app` | `fastapi/routing.py:158` | 0.26 | 0.4% |
| `_run` | `asyncio/events.py:86` | 0.25 | 0.4% |
| `_AsyncIoGreenlet.switch` | `<built-in>:0` | 0.24 | 0.4% |
| `app` | `fastapi/routing.py:445` | 0.23 | 0.4% |
| `run_sync_in_worker_thread` | `anyio/_backends/_asyncio.py:2722` | 0.22 | 0.4% |
| `run_asgi` | `uvicorn/protocols/http/h11_impl.py:423` | 0.22 | 0.4% |

## Кандидати

Сумарний час виконання коду функції, частка від 21.53 с і час на запит, який її викликає.

| Кандидат | Функція | с | Частка | Запитів з викликом | мс на запит |
|----------|---------|---|--------|--------------------|-------------|
| idempotency claim | `claim` | 0.37 | 1.7% | 1381 | 0.27 |
| idempotency save | `save` | 0.21 | 1.0% | 1381 | 0.15 |
| authenticate (окрема транзакція) | `authenticate` | 2.44 | 11.3% | 5268 | 0.46 |
