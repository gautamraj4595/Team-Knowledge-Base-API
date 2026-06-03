from __future__ import annotations

from app.bootstrap_admin import bootstrap_admin
from app.models.knowledge import User, UserRole
from app.services.auth import verify_password


def test_bootstrap_admin_creates_admin_user(db_session_factory, run_async) -> None:
    async def _exercise() -> None:
        async with db_session_factory() as session:
            user, created = await bootstrap_admin(
                session,
                email="admin@example.com",
                password="password123",
                display_name="Admin User",
                bio="Bootstrapped admin",
            )

            assert created is True
            assert user.role == UserRole.ADMIN
            assert user.email == "admin@example.com"
            assert verify_password("password123", user.password_hash)

    run_async(_exercise())


def test_bootstrap_admin_promotes_existing_user(db_session_factory, run_async) -> None:
    async def _exercise() -> None:
        async with db_session_factory() as session:
            existing_user = User(
                email="member@example.com",
                password_hash="old-hash",
                display_name="Member",
                role=UserRole.MEMBER,
                bio="Existing member",
            )
            session.add(existing_user)
            await session.commit()

            user, created = await bootstrap_admin(
                session,
                email="member@example.com",
                password="new-password123",
                display_name="Promoted Admin",
                bio="Promoted via bootstrap",
            )

            assert created is False
            assert user.role == UserRole.ADMIN
            assert user.display_name == "Promoted Admin"
            assert user.bio == "Promoted via bootstrap"
            assert verify_password("new-password123", user.password_hash)

    run_async(_exercise())
