"""The shape of shares in requests and responses (SHR-01, SHR-03)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ShareCreate(BaseModel):
    # One or more people, picked from GET /api/users (SHR-01)
    user_ids: list[uuid.UUID] = Field(min_length=1)


class SharedUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str
    # A deactivated person keeps their shares (ADM-07); the frontend can mark them
    is_active: bool


class ShareDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user: SharedUser
    # When access was given
    created_at: datetime


class ShareList(BaseModel):
    items: list[ShareDetails]
