from __future__ import annotations


def test_healthcheck(client, run_async) -> None:
    async def _exercise() -> None:
        async with await client() as api_client:
            response = await api_client.get("/api/v1/health")

        assert response.status_code == 200
        body = response.json()
        assert body["database"] == "ok"
        assert body["redis"] == "ok"
        assert body["status"] == "ok"

    run_async(_exercise())
