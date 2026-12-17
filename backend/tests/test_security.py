"""Passwords (app/core/security.py)."""

import pytest

from app.core.security import check_new_password, hash_password, verify_password


def test_a_hash_is_argon2id_and_never_contains_the_password() -> None:
    password_hash = hash_password("long enough")

    assert password_hash.startswith("$argon2id$")
    assert "long enough" not in password_hash


def test_the_same_password_gives_a_different_hash_each_time() -> None:
    # Each hash has its own random salt, so users with the same password can't be spotted in the database
    first, second = hash_password("long enough"), hash_password("long enough")

    assert first != second
    assert verify_password(first, "long enough")
    assert verify_password(second, "long enough")


def test_only_the_right_password_matches() -> None:
    password_hash = hash_password("long enough")

    assert verify_password(password_hash, "long enough")
    assert not verify_password(password_hash, "Long enough")
    assert not verify_password("not a hash", "long enough")


@pytest.mark.parametrize(
    ("password", "message"),
    [("", "Enter a new password"), ("seven77", "Use at least 8 characters")],
)
def test_a_new_password_needs_at_least_8_characters(password: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        check_new_password(password)

    assert check_new_password("eight888") == "eight888"
