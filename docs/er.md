# ER-діаграма

Сутності та схема БД зі [spec.md](../spec.md).

```mermaid
erDiagram
    users ||--o{ categories : "створює (created_by)"
    users ||--o{ expenses : "створює (created_by)"
    categories ||--o{ expenses : "містить (category_id)"

    users {
        uuid id PK
        varchar(320) email UK "NOT NULL"
        varchar(200) full_name "NOT NULL"
        varchar(16) role "NOT NULL, CHECK role IN (admin, member)"
        boolean is_active "NOT NULL, DEFAULT true"
        timestamptz created_at "NOT NULL, DEFAULT now()"
    }

    categories {
        uuid id PK
        varchar(100) name "NOT NULL, UNIQUE INDEX lower(name)"
        text description "NULL"
        boolean is_archived "NOT NULL, DEFAULT false"
        uuid created_by FK "NOT NULL, users.id ON DELETE RESTRICT"
        timestamptz created_at "NOT NULL, DEFAULT now()"
        timestamptz updated_at "NOT NULL, DEFAULT now()"
    }

    expenses {
        uuid id PK
        varchar(100) campaign "NOT NULL"
        uuid category_id FK "NOT NULL, categories.id ON DELETE RESTRICT"
        numeric amount "numeric(12,2), NOT NULL, CHECK amount > 0"
        char(3) currency "NOT NULL, CHECK currency ~ ^[A-Z]{3}$"
        date spent_on "NOT NULL"
        text note "NULL"
        uuid created_by FK "NOT NULL, users.id ON DELETE RESTRICT"
        timestamptz created_at "NOT NULL, DEFAULT now()"
        timestamptz updated_at "NOT NULL, DEFAULT now()"
        integer version "NOT NULL, DEFAULT 1, CHECK version >= 1"
    }
```
