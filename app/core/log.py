import logging
from collections.abc import MutableMapping
from typing import Any

from app.core.context import business_process_id

LOG_FORMAT = (
    "%(asctime)s %(levelname)s %(name)s "
    "[business_process_id=%(business_process_id)s] %(message)s"
)


class BusinessProcessLogger(logging.LoggerAdapter[logging.Logger]):
    """Adds business_process_id from contextvars to every log record."""

    def process(
        self, msg: Any, kwargs: MutableMapping[str, Any]
    ) -> tuple[Any, MutableMapping[str, Any]]:
        extra = dict(kwargs.get("extra") or {})
        extra["business_process_id"] = business_process_id.get()
        kwargs["extra"] = extra
        return msg, kwargs


def get_logger(name: str) -> BusinessProcessLogger:
    return BusinessProcessLogger(logging.getLogger(name), {})


def configure_logging() -> None:
    logger = logging.getLogger("app")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
        logger.addHandler(handler)
