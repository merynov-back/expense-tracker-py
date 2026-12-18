from fastapi import APIRouter

from app.core.config import get_git_sha
from app.core.db import TransactionDep, is_database_ready
from app.core.errors import ServiceUnavailableError
from app.core.log import get_logger

logger = get_logger(__name__)

router = APIRouter(tags=["health"])


@router.get("/version")
async def version() -> dict[str, str]:
    return {"sha": get_git_sha()}


@router.get("/ready")
async def ready(tx: TransactionDep) -> dict[str, str]:
    logger.info("GET /ready")
    if not await is_database_ready(tx):
        raise ServiceUnavailableError("Database is unavailable")
    return {"status": "ok"}
