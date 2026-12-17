# DEFENSE — lab2

Гілка `feat/lab2-db-integration`: прототип на статиці (`d1d1f6f`) → PostgreSQL 16 (`ed52aef`). Рішення — [adr/0002-db-di-and-logging.md](adr/0002-db-di-and-logging.md). `make check`: `44 passed`.

## Топ-3 зрізані кути / крайові випадки

| # | Що | Наслідок | Стан |
|---|----|----------|------|
| 1 | Гонка `EXISTS` → `DELETE` категорії: витрата, додана між перевіркою і видаленням, зупиняється FK `RESTRICT` | було `500`; тепер репозиторій перехоплює `IntegrityError` → `CategoryInUseError`, сервіс → `ConflictError` → `409`, транзакція відкочується, категорія лишається | виправлено; тест гонки в `test_scenarios.py` |
| 2 | Автентифікація — заголовок `X-User-Id` без перевірки секрету | будь-хто може діяти від імені користувача | тимчасове рішення прототипу |
| 3 | Немає списків/CRUD для users/categories і пагінації зі `spec.md`; «конкурентний» PATCH перевірено лише послідовно; `503` — лише на синтетичному маршруті | `409` на дубль `email`/назви недосяжний; реальний обрив БД не тестується | відкрито |

## N+1

- **Summary:** один `SELECT … GROUP BY category_id, currency` у БД; рядки не дочитуються поштучно, назви категорій не підтягуються.
- **ORM:** зв'язків (`relationship`) немає → немає lazy-load; `AsyncSession` і так забороняє неявний I/O.
- **Користувач:** завантажується один раз на запит (`Depends` кешується, одна сесія на запит).
- **Виміряно** (`before_cursor_execute`): summary — 2 запити, PATCH — 3, видалення категорії — 2; від обсягу даних не залежить.
- N+1 не виникав; ризик з'явиться разом зі списками з назвами категорій → `JOIN` / `selectinload`.

## Поведінка при збоях

| Ситуація | Поведінка | Тест |
|----------|-----------|------|
| Старт без БД | `SELECT now()` у lifespan → `RuntimeError`, застосунок не стартує | `test_db.py` |
| Втрата з'єднання | `OperationalError` / `InterfaceError` / `ConnectionError` → `503 SERVICE_UNAVAILABLE` | `test_errors.py` (синтетично) |
| Застаріла `version` | `UPDATE … WHERE version` → 0 рядків → `409`, транзакція відкочується | `test_scenarios.py` |
| Категорія з витратами | `EXISTS` → `409`; при гонці FK `ON DELETE RESTRICT` → `IntegrityError` → `409` | `test_scenarios.py` |
| Auth / права | немає або невалідний `X-User-Id`, невідомий користувач → `401`; деактивований, чужа витрата, дія admin → `403` | `test_errors.py`, `test_scenarios.py` |

## Коротко

- **Статика → БД:** усі 7 сценаріїв `spec.md` спершу на даних у пам'яті, тепер на PostgreSQL 16 (порт `5435`), схема лише через Alembic (`0001`); тести — в окремій `expense_tracker_test`.
- **Шари:** `router → service → repository → models`; між модулями — лише через `service`, перевіряє `import-linter`.
- **contextvars:** `business_process_id` задається в одному middleware; логер читає його на всіх рівнях, включно з репозиторіями (`test_logging.py`).
- **Помилки:** один глобальний обробник, формат `{"error": {"code", "message", "details"}}`.
