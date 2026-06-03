from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import get_settings


def test_expired_token_is_rejected(client, run_async, seed_user) -> None:
    user = seed_user()
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expired_token = jwt.encode(
        {
            "sub": str(user.id),
            "exp": now - timedelta(minutes=1),
            "iat": now - timedelta(minutes=2),
            "role": user.role.value,
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    async def _exercise() -> None:
        async with await client() as api_client:
            response = await api_client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {expired_token}"},
            )

        assert response.status_code == 401
        assert response.json()["detail"] == "Could not validate credentials"

    run_async(_exercise())


def test_invalid_token_is_rejected(client, run_async) -> None:
    async def _exercise() -> None:
        async with await client() as api_client:
            response = await api_client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer not-a-jwt"},
            )

        assert response.status_code == 401
        assert response.json()["detail"] == "Could not validate credentials"

    run_async(_exercise())
