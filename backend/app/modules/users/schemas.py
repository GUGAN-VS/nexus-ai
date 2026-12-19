"""The shape of the Admin's user requests and responses (ADM-01 to ADM-05)."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict

from app.core.security import NewPassword
from app.modules.users.models import Role
from app.modules.users.service import clean_email, clean_full_name

# Request fields checked with the same rules as the service and the setup command.
# A value that breaks them gets a 422 with the reason under that field.
Email = Annotated[str, AfterValidator(clean_email)]
FullName = Annotated[str, AfterValidator(clean_full_name)]


class UserCreate(BaseModel):
    email: Email
    full_name: FullName
    role: Role
    # Made up by the frontend and shown to the Admin, who gives it to the person privately.
    # The API never sends a password back.
    temporary_password: NewPassword


class UserUpdate(BaseModel):
    """Only the fields sent are changed (PATCH): {"role": "admin"} leaves is_active as it is."""

    role: Role | None = None
    is_active: bool | None = None


class PasswordReset(BaseModel):
    temporary_password: NewPassword


class UserDetails(BaseModel):
    """A user as the Admin's Users page shows them. Never includes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: Role
    is_active: bool
    # null if they have never signed in
    last_login_at: datetime | None


class UserList(BaseModel):
    items: list[UserDetails]


class UserSummary(BaseModel):
    """A person as the share picker shows them (SHR-05): enough to recognise them, nothing more."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str


class UserSummaryList(BaseModel):
    items: list[UserSummary]
