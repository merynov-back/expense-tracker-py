from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Principal:
    id: UUID
    role: str
    is_active: bool


class PrincipalStore(Protocol):
    """Port: where principals come from. Implemented by the application."""

    async def get(self, principal_id: UUID) -> Principal | None: ...
