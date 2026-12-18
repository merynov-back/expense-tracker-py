import json
import os

# PostgreSQL 16 on port 5435: separate DB for this branch and tests
# (5432/5433/5434 are used by other projects on this machine).
DEFAULT_DATABASE_URL = (
    "postgresql+asyncpg://expense:expense@localhost:5435/expense_tracker"
)


def get_database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def get_git_sha() -> str:
    """SHA of the deployed commit: Render sets RENDER_GIT_COMMIT, others GIT_SHA."""
    return os.environ.get("RENDER_GIT_COMMIT") or os.environ.get("GIT_SHA") or "unknown"
