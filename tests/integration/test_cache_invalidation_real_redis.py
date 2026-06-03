from __future__ import annotations

from app.services.cache import CacheService


def test_article_detail_cache_is_invalidated_by_comment(
    client,
    fake_cache,
    seed_user,
    auth_headers,
    run_async,
) -> None:
    author = seed_user(email="cache-author@example.com", display_name="Cache Author")
    reader = seed_user(email="cache-reader@example.com", display_name="Cache Reader")
    article_payload = {
        "title": "Cache Target",
        "content": "Cache body",
        "summary": "Cache summary",
        "status": "PUBLISHED",
        "tags": ["cache"],
    }

    async def _exercise() -> None:
        async with await client() as api_client:
            create_response = await api_client.post(
                "/api/v1/articles",
                json=article_payload,
                headers=auth_headers(author),
            )
            slug = create_response.json()["slug"]
            cache_key = CacheService.detail_key(slug)

            first_detail = await api_client.get(f"/api/v1/articles/{slug}")
            cached_payload = await fake_cache.redis.get(cache_key)
            comment_response = await api_client.post(
                f"/api/v1/comments/articles/{slug}",
                json={"content": "Invalidate this cache"},
                headers=auth_headers(reader),
            )
            invalidated_payload = await fake_cache.redis.get(cache_key)

        assert create_response.status_code == 201
        assert first_detail.status_code == 200
        assert cached_payload is not None
        assert comment_response.status_code == 201
        assert invalidated_payload is None

    run_async(_exercise())
