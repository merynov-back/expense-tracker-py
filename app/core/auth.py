from typing import Annotated
from uuid import UUID

from fastapi import Header

from app.core.errors import UnauthorizedError


async def get_current_user_id(
    x_user_id: Annotated[str | None, Header()] = None,
) -> UUID:
    """Temporary prototype credentials: user id in the X-User-Id header."""
    if x_user_id is None:
        raise UnauthorizedError("Missing credentials")
    try:
        return UUID(x_user_id)
    except ValueError as exc:
        raise UnauthorizedError("Invalid credentials") from exc
