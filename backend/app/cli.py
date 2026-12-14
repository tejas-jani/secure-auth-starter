"""Management commands.

uv run python -m app.cli create-admin --email admin@example.com --password Admin1234
uv run python -m app.cli cleanup     # delete expired tokens and old login attempts now
"""

import argparse
import asyncio
import getpass

from pydantic import TypeAdapter, ValidationError

from app.api.schemas.common import Email, NewPassword, PersonName
from app.core.security import hash_password
from app.db.session import SessionFactory, engine
from app.models import UserRole
from app.repositories.user_repository import UserRepository
from app.services.maintenance_service import delete_expired_data


async def create_admin(name: str, email: str, password: str) -> None:
    async with SessionFactory() as session:
        users = UserRepository(session)
        existing = await users.get_by_email(email)
        if existing:
            existing.role = UserRole.ADMIN
            existing.is_email_verified = True
            print(f"Existing user {email} is now an admin.")
        else:
            await users.create(
                name=name,
                email=email,
                password_hash=hash_password(password),
                role=UserRole.ADMIN,
                is_email_verified=True,
            )
            print(f"Admin {email} created.")
        await session.commit()
    await engine.dispose()


async def cleanup() -> None:
    async with SessionFactory() as session:
        result = await delete_expired_data(session)
    await engine.dispose()
    print(
        f"Deleted {result.refresh_tokens} refresh tokens, {result.one_time_tokens} email links "
        f"and {result.login_attempts} login attempts."
    )


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    admin = sub.add_parser("create-admin", help="Create an admin (or promote an existing user)")
    admin.add_argument("--name", default="Admin")
    admin.add_argument("--email", required=True)
    admin.add_argument("--password", help="Prompted for if omitted")
    sub.add_parser("cleanup", help="Delete expired tokens and old login attempts")
    args = parser.parse_args()

    if args.command == "cleanup":
        asyncio.run(cleanup())
        return

    password = args.password or getpass.getpass("Password: ")
    try:
        name = TypeAdapter(PersonName).validate_python(args.name)
        email = TypeAdapter(Email).validate_python(args.email)
        password = TypeAdapter(NewPassword).validate_python(password)
    except ValidationError as exc:
        parser.error(exc.errors()[0]["msg"].removeprefix("Value error, "))

    asyncio.run(create_admin(name, email, password))


if __name__ == "__main__":
    main()
