"""Indexes created by make indexes (CREATE INDEX CONCURRENTLY), not by migrations.

Alembic ignores these names (alembic/env.py), scripts/create_indexes.py creates them.
"""

CONCURRENT_INDEXES = {
    "ix_expenses_created_by": (
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_expenses_created_by "
        "ON expenses (created_by)"
    ),
}
