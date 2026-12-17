"""The shape of sign-in requests and responses. FastAPI checks them and shows them in the API docs."""

import uuid

from pydantic import BaseModel, ConfigDict

from app.core.security import NewPassword
from app.modules.users.models import Role


class SignInRequest(BaseModel):
    # Not checked for shape here: a wrong email gets the same answer as a wrong password
    email: str
    password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    # Checked against the password rules (AUTH-10): a short one gets a 422 with the reason for this field
    new_password: NewPassword


class SignedInUser(BaseModel):
    """The signed-in user, as the frontend needs them. Never includes the password hash."""

    # Lets Pydantic read the values from a User object's attributes
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: Role
    # True after an Admin set a temporary password: the frontend asks for a new one first (AUTH-08)
    must_change_password: bool
