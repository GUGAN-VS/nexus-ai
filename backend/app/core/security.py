"""Passwords (SEC-01, ADR-004): the rule for new passwords, and hashing with Argon2id.

A hash is one-way: the password can't be worked out from it. To check a password at sign-in, the typed
password is hashed the same way and compared. Argon2id is slow and needs a lot of memory on purpose:
for one sign-in that costs a fraction of a second, but it makes trying millions of guesses against a
stolen copy of the database impractical. Each hash also contains a random salt, so two users with the
same password get different hashes.
"""

from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from pydantic import AfterValidator

# Decided in the prototype review (AUTH-10). The frontend checks the same rule (frontend/src/lib/validation.ts).
MIN_PASSWORD_LENGTH = 8

# argon2-cffi's default settings, which follow RFC 9106's recommendation (64 MiB of memory, 3 passes).
# Each hash records the settings it was made with, so they can be raised later without breaking old hashes.
_hasher = PasswordHasher()


def check_new_password(password: str) -> str:
    """Returns the password if it follows the rules; otherwise raises ValueError saying what to fix."""
    if not password:
        raise ValueError("Enter a new password.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Use at least {MIN_PASSWORD_LENGTH} characters.")
    return password


# A request field that must follow the password rules, e.g. `new_password: NewPassword`.
# A password that breaks them gets a 422 with the reason under that field (docs/API.md §4).
NewPassword = Annotated[str, AfterValidator(check_new_password)]


def hash_password(password: str) -> str:
    """Slow on purpose. Async code runs it in a thread (asyncio.to_thread), so other requests aren't held up."""
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """True if the password matches the hash."""
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        # A wrong password, or something that isn't an Argon2 hash
        return False
