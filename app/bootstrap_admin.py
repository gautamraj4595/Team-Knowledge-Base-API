from __future__ import annotations

import argparse
import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionLocal
from app.models.knowledge import User, UserRole
from app.services.auth import hash_password


async def bootstrap_admin(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    display_name: str,
    bio: str | None = None,
) -> tuple[User, bool]:
    normalized_email = email.strip().lower()
    user = await session.scalar(select(User).where(User.email == normalized_email))
    created = user is None

    if user is None:
        user = User(
            email=normalized_email,
            password_hash=hash_password(password),
            display_name=display_name,
            role=UserRole.ADMIN,
            bio=bio,
        )
        session.add(user)
    else:
        user.display_name = display_name
        user.password_hash = hash_password(password)
        user.role = UserRole.ADMIN
        user.bio = bio

    await session.commit()
    await session.refresh(user)
    return user, created


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Create or promote an admin user.")
    parser.add_argument("--email", required=True, help="Admin email address")
    parser.add_argument("--password", required=True, help="Admin password")
    parser.add_argument("--display-name", required=True, help="Admin display name")
    parser.add_argument("--bio", default=None, help="Optional admin bio")
    return parser


async def main() -> None:
    args = build_parser().parse_args()

    async with SessionLocal() as session:
        user, created = await bootstrap_admin(
            session,
            email=args.email,
            password=args.password,
            display_name=args.display_name,
            bio=args.bio,
        )

    action = "created" if created else "updated"
    print(f"Admin {action}: {user.email}")


if __name__ == "__main__":
    asyncio.run(main())
