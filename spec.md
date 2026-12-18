# Spec: Campaign Expense Tracker API

**Стек:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async), PostgreSQL, Alembic, pytest.
**Мета:** REST API для обліку витрат рекламних кампаній за категоріями з прив'язкою до користувачів.

## Модулі та межі залежностей

Кожен модуль = `router` → `service` → `repository` → `models`. Міжмодульні виклики — лише через публічний `service` (не через чужий `repository`/`models`).

| Модуль       | Відповідає за                           | Може залежати від                       | Не може залежати від       |
|--------------|-----------------------------------------|-----------------------------------------|----------------------------|
| `users`      | користувачі, ролі, автентифікація       | `core`                                  | `categories`, `expenses`   |
| `categories` | довідник категорій витрат               | `core`, `users` (service)               | `expenses`                 |
| `expenses`   | витрати кампаній, агрегати              | `core`, `users`, `categories` (service) | —                          |
| `core`       | конфіг, сесія БД, помилки, auth-залежності | —                                    | будь-які доменні модулі    |

Граф залежностей (стрілка = «залежить від»), без циклів:

- `users → core`
- `categories → users, core`
- `expenses → categories, users, core`

## Сутності

- **User**: `id (UUID)`, `email (unique)`, `full_name`, `role (admin|member)`, `is_active`, `created_at`.
- **Category**: `id`, `name (unique, без урахування регістру)`, `description?`, `is_archived`, `created_by → User`, `created_at`, `updated_at`.
- **Expense**: `id`, `campaign` (рядок-ідентифікатор кампанії), `category_id → Category`, `amount (Decimal(12,2), > 0)`, `currency (ISO 4217, 3 символи)`, `spent_on (date)`, `note?`, `created_by → User`, `created_at`, `updated_at`, `version (int)` — для оптимістичного блокування.

ER-діаграма: [docs/er.md](docs/er.md).

## Схема БД

**users**

| Колонка      | Тип            | Обмеження                                      |
|--------------|----------------|------------------------------------------------|
| `id`         | `uuid`         | PK                                             |
| `email`      | `varchar(320)` | NOT NULL, UNIQUE                               |
| `full_name`  | `varchar(200)` | NOT NULL                                       |
| `role`       | `varchar(16)`  | NOT NULL, CHECK `role IN ('admin', 'member')`  |
| `is_active`  | `boolean`      | NOT NULL, DEFAULT `true`                       |
| `created_at` | `timestamptz`  | NOT NULL, DEFAULT `now()`                      |

**categories**

| Колонка       | Тип            | Обмеження                                     |
|---------------|----------------|-----------------------------------------------|
| `id`          | `uuid`         | PK                                            |
| `name`        | `varchar(100)` | NOT NULL; UNIQUE INDEX на `lower(name)`       |
| `description` | `text`         | NULL                                          |
| `is_archived` | `boolean`      | NOT NULL, DEFAULT `false`                     |
| `created_by`  | `uuid`         | NOT NULL, FK → `users.id` ON DELETE RESTRICT  |
| `created_at`  | `timestamptz`  | NOT NULL, DEFAULT `now()`                     |
| `updated_at`  | `timestamptz`  | NOT NULL, DEFAULT `now()`                     |

**expenses**

| Колонка       | Тип             | Обмеження                                          |
|---------------|-----------------|----------------------------------------------------|
| `id`          | `uuid`          | PK                                                 |
| `campaign`    | `varchar(100)`  | NOT NULL                                           |
| `category_id` | `uuid`          | NOT NULL, FK → `categories.id` ON DELETE RESTRICT  |
| `amount`      | `numeric(12,2)` | NOT NULL, CHECK `amount > 0`                       |
| `currency`    | `char(3)`       | NOT NULL, CHECK `currency ~ '^[A-Z]{3}$'`          |
| `spent_on`    | `date`          | NOT NULL                                           |
| `note`        | `text`          | NULL                                               |
| `created_by`  | `uuid`          | NOT NULL, FK → `users.id` ON DELETE RESTRICT       |
| `created_at`  | `timestamptz`   | NOT NULL, DEFAULT `now()`                          |
| `updated_at`  | `timestamptz`   | NOT NULL, DEFAULT `now()`                          |
| `version`     | `integer`       | NOT NULL, DEFAULT `1`, CHECK `version >= 1`        |

Індекси `expenses`: `(campaign, spent_on)` — фільтри та summary; `(category_id)` — FK і перевірка перед видаленням категорії.

## Сценарії та очікувана поведінка

| # | Сценарій | Запит | Хто | Успіх | Очікувана поведінка / помилки |
|---|----------|-------|-----|-------|-------------------------------|
| 1 | Створення витрати | `POST /expenses` | member, admin | `201`, тіло з `version = 1` | категорії немає або вона архівна → `422` |
| 2 | Оновлення витрати | `PATCH /expenses/{id}` (з `version`) | автор, admin | `200`, `version += 1`, `updated_at` оновлено | чужа → `403`; немає → `404`; `version` застаріла → `409` |
| 3 | Видалення витрати | `DELETE /expenses/{id}` | автор, admin | `204` | чужа → `403`; немає → `404` |
| 4 | Архівація категорії | `POST /categories/{id}/archive` | admin | `200`, `is_archived = true` | наявні витрати зберігаються; member → `403`; немає → `404` |
| 5 | Видалення категорії | `DELETE /categories/{id}` | admin | `204` | є витрати → `409`; member → `403`; немає → `404` |
| 6 | Деактивація користувача | `POST /users/{id}/deactivate` | admin | `200`, `is_active = false` | витрати лишаються; вхід деактивованого → `403`; member → `403`; немає → `404` |
| 7 | Звіт | `GET /expenses/summary?campaign=&from=&to=` | member, admin | `200`, суми за категоріями та валютами | без конвертації валют |

## Основні запити (SQL)

1. **Створення витрати** — перевірка категорії, потім вставка:
   `SELECT id FROM categories WHERE id = :category_id AND is_archived = false;` → немає рядка → `422`.
   `INSERT INTO expenses (id, campaign, category_id, amount, currency, spent_on, note, created_by) VALUES (...) RETURNING *;`
2. **PATCH з перевіркою version:**
   `UPDATE expenses SET <поля>, version = version + 1, updated_at = now() WHERE id = :id AND version = :version RETURNING *;`
   0 рядків → `SELECT 1 FROM expenses WHERE id = :id`: є → `409`, немає → `404`.
3. **Видалення витрати:** `DELETE FROM expenses WHERE id = :id;` → 0 рядків → `404`.
4. **Архівація категорії:** `UPDATE categories SET is_archived = true, updated_at = now() WHERE id = :id;` → 0 рядків → `404`.
5. **Видалення категорії** (в одній транзакції):
   `SELECT EXISTS (SELECT 1 FROM expenses WHERE category_id = :id);` → `true` → `409`.
   `DELETE FROM categories WHERE id = :id;` → 0 рядків → `404`. FK `ON DELETE RESTRICT` — гарантія на рівні БД.
6. **Деактивація користувача:** `UPDATE users SET is_active = false WHERE id = :id;` → 0 рядків → `404`.
7. **Summary без конвертації валют:**
   `SELECT category_id, currency, SUM(amount) AS total FROM expenses WHERE campaign = :campaign AND spent_on BETWEEN :from AND :to GROUP BY category_id, currency;`

## Сценарії помилок

Усі помилки повертаються в єдиному форматі `{"error": {"code", "message", "details"}}`.

| HTTP | `error.code` | Коли |
|------|--------------|------|
| `400` | `BAD_REQUEST` | тіло запиту не парситься (невалідний JSON) |
| `401` | `UNAUTHORIZED` | відсутні або невалідні облікові дані |
| `403` | `FORBIDDEN` | немає прав (member змінює чужу витрату, дії лише для admin); вхід деактивованого користувача |
| `404` | `NOT_FOUND` | ресурс за `id` не існує |
| `409` | `CONFLICT` | застаріла `version`; видалення категорії з витратами; дубль `email` або назви категорії |
| `422` | `VALIDATION_ERROR` | помилка валідації полів (`amount ≤ 0`, невірна валюта, відсутня `version`); категорії немає або вона архівна |
| `500` | `INTERNAL_ERROR` | неочікувана помилка; `details` не містить внутрішніх деталей |
| `503` | `SERVICE_UNAVAILABLE` | БД недоступна |

## Нефункціональні вимоги

- Усі грошові значення — `Decimal`, не `float`.
- Пагінація списків (`limit ≤ 100`, `offset`), фільтри за `campaign`, `category_id`, датами.
- Єдиний формат помилок: `{"error": {"code", "message", "details"}}`.
- Міграції лише через Alembic; зміни в архітектурі фіксуються в `adr/`.

## Out of scope

- Конвертація валют у звітах.
- Фонові черги та воркери.
- Білінг і оплати.
- Складні організації та ролі, окрім `admin` і `member`.

## Критерії приймання

- [ ] CRUD для users/categories/expenses доступний і описаний в OpenAPI (`/docs`).
- [ ] Імпорти відповідають таблиці меж: перевірка `import-linter` запускається через `make lint-imports` і в git-хуку `pre-commit`.
- [ ] Конкурентний PATCH із застарілою `version` повертає `409`.
- [ ] Не можна створити витрату в архівній категорії та видалити категорію з витратами.
- [ ] Права: member не може змінювати чужі витрати та категорії (`403`).
- [ ] `amount ≤ 0` або невірна валюта → `422`.
- [ ] Summary коректно агрегує суми (перевірено тестами з фіксованими даними).
- [ ] Покриття тестами сервісного шару ≥ 80%; `ruff` і `mypy --strict` без помилок.
- [ ] Кожне правило меж модулів зі spec.md має контракт import-linter; git-хуки вмикаються на свіжому клоні через make hooks.
