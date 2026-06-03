from __future__ import annotations


def test_register_login_and_get_profile(client, run_async) -> None:
    register_payload = {
        "email": "alice@example.com",
        "password": "password123",
        "display_name": "Alice",
        "bio": "Writes docs",
    }

    async def _exercise() -> None:
        async with await client() as api_client:
            register_response = await api_client.post("/api/v1/auth/register", json=register_payload)
            login_response = await api_client.post(
                "/api/v1/auth/login",
                json={"username": register_payload["email"], "password": register_payload["password"]},
            )

            token = login_response.json()["access_token"]
            profile_response = await api_client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {token}"},
            )

        assert register_response.status_code == 201
        assert login_response.status_code == 200
        assert profile_response.status_code == 200
        assert profile_response.json()["email"] == register_payload["email"]
        assert profile_response.json()["display_name"] == register_payload["display_name"]

    run_async(_exercise())
