"""Pydantic request/response models (the API's validation boundary)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

BIGINT_MIN = -(2**63)
BIGINT_MAX = 2**63 - 1


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)
    number: int = Field(ge=BIGINT_MIN, le=BIGINT_MAX)


class JobOut(BaseModel):
    id: UUID
    name: str
    number: int
    status: Literal["pending", "running", "done", "failed"]
    created_at: datetime
