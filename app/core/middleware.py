from uuid import uuid4

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.context import business_process_id
from app.core.log import get_logger

logger = get_logger(__name__)


class BusinessProcessMiddleware:
    """Single place where business_process_id is initialised for a request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        # Each request runs in its own task with its own context copy,
        # so the value does not leak into other requests.
        business_process_id.set(str(uuid4()))
        logger.info("request %s %s", scope["method"], scope["path"])
        await self.app(scope, receive, send)
