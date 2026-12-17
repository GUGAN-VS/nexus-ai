"""The setup command (app/cli.py). The tests type the answers by replacing input() and getpass()."""

import pytest
from sqlalchemy import URL, text

from app.cli import ask, ask_new_password, main
from app.core.config import get_settings
from app.core.database import create_sync_engine
from app.core.security import verify_password
from app.modules.users.service import clean_email


def answer_with(monkeypatch: pytest.MonkeyPatch, target: str, answers: list[str]) -> None:
    """Replaces `target` (input or getpass) with a function that returns these answers, one per question."""
    replies = iter(answers)
    monkeypatch.setattr(target, lambda prompt="": next(replies))


def test_ask_repeats_the_question_until_the_answer_is_valid(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answer_with(monkeypatch, "builtins.input", ["not an email", "Asha@Example.com"])

    assert ask("Email: ", clean_email) == "asha@example.com"
    assert "Enter a valid email address" in capsys.readouterr().out


def test_ask_new_password_refuses_short_and_mismatched_passwords(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Too short; then a good password with a mistyped repeat; then a good password typed twice
    answer_with(monkeypatch, "getpass.getpass", ["short", "long enough", "different", "long enough", "long enough"])

    assert ask_new_password() == "long enough"
    output = capsys.readouterr().out
    assert "Use at least 8 characters." in output
    assert "The passwords don't match." in output


def test_create_admin_saves_an_admin_account(
    test_database_url: URL, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Point the command at the test database. Settings are read once and kept, so clear them before and after.
    monkeypatch.setenv("DATABASE_URL", test_database_url.render_as_string(hide_password=False))
    get_settings.cache_clear()
    answer_with(monkeypatch, "builtins.input", [" First.Admin@Example.com ", "Asha Rao"])
    answer_with(monkeypatch, "getpass.getpass", ["long enough", "long enough"])

    engine = create_sync_engine(test_database_url)
    try:
        assert main(["create-admin"]) == 0
        with engine.connect() as connection:
            saved = connection.execute(text("SELECT email, full_name, role, password_hash FROM users")).one()
            logged = connection.execute(text("SELECT actor_id, action, details FROM audit_entries")).one()
    finally:
        get_settings.cache_clear()
        # This test doesn't use the session fixtures, so it empties the tables itself.
        # CASCADE also empties the tables that point to users, such as sessions.
        with engine.begin() as connection:
            connection.execute(text("TRUNCATE users CASCADE"))
        engine.dispose()

    assert saved.email == "first.admin@example.com"
    assert saved.full_name == "Asha Rao"
    assert saved.role == "admin"
    assert verify_password(saved.password_hash, "long enough")
    # In the audit log (ADM-08), an account made by the setup command has no actor
    assert logged.actor_id is None
    assert logged.action == "user.created"
    assert logged.details == {"role": "admin"}
    assert "can now sign in as an Admin" in capsys.readouterr().out
