"""Commands for whoever runs the server. From the backend folder, with the virtual environment active:

    python -m app.cli create-admin

create-admin makes an Admin account (AUTH-06): the first one when installing, or another one later if
every Admin has lost access. Running it needs access to the server, not to the app.
It asks for the password instead of taking it as an argument, because arguments are saved in the
terminal's history.
"""

import argparse
import asyncio
import getpass
import sys
from collections.abc import Callable

from sqlalchemy.exc import OperationalError

from app.core.database import create_async_db_engine, create_session_factory
from app.core.security import MIN_PASSWORD_LENGTH, check_new_password
from app.modules.users.service import EmailTakenError, clean_email, clean_full_name, create_user


def ask(prompt: str, clean: Callable[[str], str]) -> str:
    """Asks until `clean` accepts the answer. `clean` returns the cleaned answer or raises ValueError."""
    while True:
        try:
            return clean(input(prompt))
        except ValueError as problem:
            print(problem)


def ask_new_password() -> str:
    """Asks for a password twice, without showing it, until it follows the rules and both match."""
    while True:
        prompt = f"Password (at least {MIN_PASSWORD_LENGTH} characters; it isn't shown as you type): "
        try:
            password = check_new_password(getpass.getpass(prompt))
        except ValueError as problem:
            print(problem)
            continue
        if getpass.getpass("Type the password again: ") == password:
            return password
        print("The passwords don't match. Try again.")


async def create_admin(email: str, full_name: str, password: str) -> None:
    engine = create_async_db_engine()
    try:
        async with create_session_factory(engine)() as session:
            await create_user(session, email=email, full_name=full_name, password=password, role="admin")
            await session.commit()
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    """Returns the exit code: 0 when it worked."""
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="Nexus AI server commands.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("create-admin", help="create an Admin account (AUTH-06)")
    parser.parse_args(argv)

    print("Create an Admin account for Nexus AI.")
    try:
        email = ask("Email: ", clean_email)
        full_name = ask("Full name: ", clean_full_name)
        password = ask_new_password()
        # psycopg's async mode needs the Selector event loop on Windows (see app/core/database.py)
        asyncio.run(create_admin(email, full_name, password), loop_factory=asyncio.SelectorEventLoop)
    except (KeyboardInterrupt, EOFError):
        # Ctrl+C, or the input ended
        print("\nCancelled. No account was created.")
        return 1
    except EmailTakenError as error:
        print(f"{error.detail} No account was created.", file=sys.stderr)
        return 1
    except OperationalError:
        print("Can't reach the database. Start it in the repository root with: docker compose up -d", file=sys.stderr)
        return 1

    print(f"Done. {email} can now sign in as an Admin.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
