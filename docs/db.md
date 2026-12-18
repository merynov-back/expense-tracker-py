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
