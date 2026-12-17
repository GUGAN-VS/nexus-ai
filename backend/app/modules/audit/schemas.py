"""The shape of the audit log in responses (ADM-08)."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.modules.audit.models import AuditAction


class AuditUser(BaseModel):
    """Who acted, or who was acted on: enough for the frontend to show a name."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str


class AuditEntryDetails(BaseModel):
    """One Admin action. The frontend turns it into a sentence, such as "Asha Menon deactivated Ravi Kumar"."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    # null: the setup command (python -m app.cli create-admin)
    actor: AuditUser | None
    action: AuditAction
    # null when the action wasn't on an account
    target: AuditUser | None
    details: dict[str, Any]


class AuditEntryList(BaseModel):
    items: list[AuditEntryDetails]
