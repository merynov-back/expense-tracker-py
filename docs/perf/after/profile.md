# Профіль сервера під навантаженням

`/version`: `d8ea32ecbade7f2fe7de97021f93f4a8357b83e0`. Згенеровано `make profile`.

## Параметри

- Один прогін `make load`: 20 користувачів, spawn rate 20/с, 60 с, свіжа копія `expense_tracker_load`.
- pyinstrument у процесі uvicorn на весь час роботи, інтервал 1 мс, `async_mode=disabled` (головний потік).
- Час у селекторі (`selectors.select`) = event loop чекає на сокети (відповіді БД або нові запити locust).
- Час БД: `pg_stat_database.active_time` бази після прогону (виконання SQL на сервері БД, сума по з'єднаннях).

## Затримки під профайлером

| Ендпоінт | Запитів | p50 | p95 | p99 | rps |
|----------|---------|-----|-----|-----|-----|
| GET /expenses/summary | 3385 | 9 | 18 | 63 | 56.7 |
| GET /ready | 263 | 5 | 10 | 25 | 4.4 |
| PATCH /expenses/{id} | 570 | 10 | 21 | 73 | 9.5 |
| POST /expenses | 1403 | 14 | 26 | 130 | 23.5 |
| Aggregated | 5621 | 10 | 21 | 73 | 94.1 |

## CPU проти очікування

| Показник | Значення |
|----------|----------|
| Тривалість сесії профайлера, с | 60.54 |
| CPU процесу за pyinstrument, с | 22.75 |
| Виконання коду (поза селектором), с | 20.06 (33.1%) |
| Очікування в селекторі, с | 40.48 (66.9%) |
| Запитів | 5621 |
| Середня затримка запиту (locust), мс | 12.39 |
| Виконання коду на запит, мс | 3.57 |
| Час БД (`active_time`), с | 6.47 |
| Час БД на запит, мс | 1.15 |
| Комітів / відкатів | 5907 / 2 |
| Комітів на запит | 1.05 |

## Топ функцій застосунку за сумарним часом

Частка від часу виконання коду (20.06 с).

| Функція | Файл | с | Частка |
|---------|------|---|--------|
| `__call__` | `app/core/middleware.py:17` | 13.08 | 65.2% |
| `run` | `app/core/db.py:79` | 4.35 | 21.7% |
| `get_summary` | `app/expenses/router.py:42` | 2.27 | 11.3% |
| `summary` | `app/expenses/service.py:95` | 2.13 | 10.6% |
| `create_expense` | `app/expenses/router.py:28` | 2.00 | 10.0% |
| `create` | `app/expenses/service.py:35` | 1.90 | 9.5% |
| `work` | `app/expenses/service.py:43` | 1.46 | 7.3% |
| `work` | `app/expenses/service.py:100` | 1.22 | 6.1% |
| `summary` | `app/expenses/repository.py:61` | 1.17 | 5.8% |
| `update_expense` | `app/expenses/router.py:54` | 0.50 | 2.5% |
| `update` | `app/expenses/service.py:61` | 0.47 | 2.3% |
| `claim` | `app/core/idempotency.py:50` | 0.44 | 2.2% |
| `add` | `app/expenses/repository.py:18` | 0.35 | 1.8% |
| `get_current_user` | `app/users/service.py:97` | 0.34 | 1.7% |
| `work` | `app/expenses/service.py:66` | 0.34 | 1.7% |

## Топ функцій за власним часом

Частка від тривалості сесії (60.54 с).

| Функція | Файл | с | Частка |
|---------|------|---|--------|
| `kqueue.control` | `<built-in>:0` | 40.26 | 66.5% |
| `solve_dependencies` | `fastapi/dependencies/utils.py:690` | 0.72 | 1.2% |
| `_run_once` | `asyncio/base_events.py:1922` | 0.37 | 0.6% |
| `socket.recv` | `<built-in>:0` | 0.37 | 0.6% |
| `run_sync_in_worker_thread` | `anyio/_backends/_asyncio.py:2722` | 0.29 | 0.5% |
| `_run` | `asyncio/events.py:86` | 0.29 | 0.5% |
| `isinstance` | `<built-in>:0` | 0.28 | 0.5% |
| `socket.send` | `<built-in>:0` | 0.28 | 0.5% |
| `_AsyncIoGreenlet.switch` | `<built-in>:0` | 0.26 | 0.4% |
| `run_sync` | `anyio/to_thread.py:27` | 0.26 | 0.4% |
| `MainThread` | `<thread>:8288117120` | 0.26 | 0.4% |
| `app` | `fastapi/routing.py:445` | 0.26 | 0.4% |
| `app` | `fastapi/routing.py:158` | 0.25 | 0.4% |
| `__init__` | `logging/__init__.py:298` | 0.24 | 0.4% |
| `_generate_cache_key` | `sqlalchemy/sql/cache_key.py:209` | 0.23 | 0.4% |

## Кандидати

Сумарний час виконання коду функції, частка від 20.06 с і час на запит, який її викликає.

| Кандидат | Функція | с | Частка | Запитів з викликом | мс на запит |
|----------|---------|---|--------|--------------------|-------------|
| idempotency claim | `claim` | 0.44 | 2.2% | 1403 | 0.31 |
| idempotency save | `save` | 0.24 | 1.2% | 1403 | 0.17 |
| authenticate | `authenticate` | 0.33 | 1.7% | 5358 | 0.06 |
