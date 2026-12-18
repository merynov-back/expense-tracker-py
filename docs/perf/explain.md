# EXPLAIN ANALYZE

Згенеровано `make explain` на локальній БД після `make seed-load`. Кожен запит виконано один раз для прогріву кешу, потім виміряно; усе відкочено.

- PostgreSQL: 16.16 (Debian 16.16-1.pgdg13+1)
- Рядків у `expenses`: 100003
- Індекси `expenses`: `expenses_pkey`, `ix_expenses_campaign_spent_on`, `ix_expenses_category_id`, `ix_expenses_created_by`

## GET /expenses/summary

```sql
SELECT expenses.category_id, expenses.currency, sum(expenses.amount) AS total 
FROM expenses 
WHERE expenses.campaign = $1::VARCHAR AND expenses.spent_on BETWEEN $2::DATE AND $3::DATE GROUP BY expenses.category_id, expenses.currency
```

Params: `('load-00', datetime.date(2026, 3, 1), datetime.date(2026, 3, 31))`

```
HashAggregate  (cost=1002.99..1003.40 rows=33 width=52) (actual time=0.241..0.241 rows=3 loops=1)
  Group Key: category_id, currency
  Batches: 1  Memory Usage: 24kB
  Buffers: shared hit=327
  ->  Bitmap Heap Scan on expenses  (cost=9.86..999.71 rows=437 width=26) (actual time=0.041..0.191 rows=411 loops=1)
        Recheck Cond: (((campaign)::text = 'load-00'::text) AND (spent_on >= '2026-03-01'::date) AND (spent_on <= '2026-03-31'::date))
        Heap Blocks: exact=324
        Buffers: shared hit=327
        ->  Bitmap Index Scan on ix_expenses_campaign_spent_on  (cost=0.00..9.76 rows=437 width=0) (actual time=0.023..0.023 rows=411 loops=1)
              Index Cond: (((campaign)::text = 'load-00'::text) AND (spent_on >= '2026-03-01'::date) AND (spent_on <= '2026-03-31'::date))
              Buffers: shared hit=3
Planning:
  Buffers: shared hit=4
Planning Time: 0.070 ms
Execution Time: 0.259 ms
```

## PATCH /expenses/{id}: select by id

```sql
SELECT expenses.id, expenses.campaign, expenses.category_id, expenses.amount, expenses.currency, expenses.spent_on, expenses.note, expenses.created_by, expenses.created_at, expenses.updated_at, expenses.version 
FROM expenses 
WHERE expenses.id = $1::UUID
```

Params: `(UUID('30000000-0000-0000-0000-000000000000'),)`

```
Index Scan using expenses_pkey on expenses  (cost=0.42..8.44 rows=1 width=122) (actual time=0.002..0.002 rows=1 loops=1)
  Index Cond: (id = '30000000-0000-0000-0000-000000000000'::uuid)
  Buffers: shared hit=4
Planning Time: 0.011 ms
Execution Time: 0.004 ms
```

## PATCH /expenses/{id}: update with version

```sql
UPDATE expenses SET amount=$1::NUMERIC(12, 2), updated_at=now(), version=(expenses.version + $2::INTEGER) WHERE expenses.id = $3::UUID AND expenses.version = $4::INTEGER RETURNING expenses.id, expenses.campaign, expenses.category_id, expenses.amount, expenses.currency, expenses.spent_on, expenses.note, expenses.created_by, expenses.created_at, expenses.updated_at, expenses.version
```

Params: `(Decimal('11.00'), 1, UUID('30000000-0000-0000-0000-000000000000'), 1)`

```
Update on expenses  (cost=0.42..8.44 rows=1 width=34) (actual time=0.048..0.049 rows=1 loops=1)
  Buffers: shared hit=7
  ->  Index Scan using expenses_pkey on expenses  (cost=0.42..8.44 rows=1 width=34) (actual time=0.007..0.007 rows=1 loops=1)
        Index Cond: (id = '30000000-0000-0000-0000-000000000000'::uuid)
        Filter: (version = 1)
        Buffers: shared hit=4
Planning Time: 0.015 ms
Execution Time: 0.055 ms
```

## Category check (ensure_active)

```sql
SELECT categories.id, categories.name, categories.description, categories.is_archived, categories.created_by, categories.created_at, categories.updated_at 
FROM categories 
WHERE categories.id = $1::UUID
```

Params: `(UUID('20000000-0000-0000-0000-000000000000'),)`

```
Index Scan using categories_pkey on categories  (cost=0.14..8.16 rows=1 width=299) (actual time=0.002..0.002 rows=1 loops=1)
  Index Cond: (id = '20000000-0000-0000-0000-000000000000'::uuid)
  Buffers: shared hit=2
Planning Time: 0.012 ms
Execution Time: 0.004 ms
```
