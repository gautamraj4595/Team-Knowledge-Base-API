from __future__ import annotations


def test_auth_register_is_limited_to_ten_requests_per_fifteen_minutes(client, run_async) -> None:
    payload = {
        "email": "limit@example.com",
        "password": "password123",
        "display_name": "Limiter",
        "bio": "Rate limit test",
    }

    async def _exercise() -> None:
        async with await client() as api_client:
            responses = [await api_client.post("/api/v1/auth/register", json=payload) for _ in range(11)]

        assert [response.status_code for response in responses[:10]] == [201] + [409] * 9
        assert responses[10].status_code == 429

    run_async(_exercise())


def test_auth_login_is_limited_to_ten_requests_per_fifteen_minutes(client, run_async, seed_user) -> None:
    seed_user(email="login-limit@example.com", display_name="Login Limit")
    payload = {
        "username": "login-limit@example.com",
        "password": "wrong-password",
    }

    async def _exercise() -> None:
        async with await client() as api_client:
            responses = [await api_client.post("/api/v1/auth/login", json=payload) for _ in range(11)]

        assert [response.status_code for response in responses[:10]] == [401] * 10
        assert responses[10].status_code == 429

    run_async(_exercise())


def test_auth_me_is_limited_to_ten_requests_per_fifteen_minutes(
    client,
    run_async,
    seed_user,
    auth_headers,
) -> None:
    user = seed_user(email="me-limit@example.com", display_name="Profile Limit")

    async def _exercise() -> None:
        async with await client() as api_client:
            responses = [await api_client.get("/api/v1/auth/me", headers=auth_headers(user)) for _ in range(11)]

        assert [response.status_code for response in responses[:10]] == [200] * 10
        assert responses[10].status_code == 429

    run_async(_exercise())


def test_auth_update_me_is_limited_to_ten_requests_per_fifteen_minutes(
    client,
    run_async,
    seed_user,
    auth_headers,
) -> None:
    user = seed_user(email="patch-limit@example.com", display_name="Patch Limit")

    async def _exercise() -> None:
        async with await client() as api_client:
            responses = [
                await api_client.patch(
                    "/api/v1/auth/me",
                    json={"bio": f"bio {attempt}"},
                    headers=auth_headers(user),
                )
                for attempt in range(11)
            ]

        assert [response.status_code for response in responses[:10]] == [200] * 10
        assert responses[9].json()["bio"] == "bio 9"
        assert responses[10].status_code == 429

    run_async(_exercise())
