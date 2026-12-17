from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


@dataclass
class Category:
    id: UUID
    name: str
    description: str | None
    is_archived: bool
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    is_archived: bool
    created_by: UUID
    created_at: datetime
    updated_at: datetime
