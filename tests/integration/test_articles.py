from __future__ import annotations

from app.models.knowledge import UserRole


def test_authenticated_user_can_create_article_and_list_own_drafts(
    client,
    run_async,
    seed_user,
    auth_headers,
) -> None:
    user = seed_user()
    payload = {
        "title": "Draft Article",
        "content": "Hello",
        "summary": "Short",
        "status": "DRAFT",
        "tags": ["FastAPI", "Testing"],
    }

    async def _exercise() -> None:
        async with await client() as api_client:
            create_response = await api_client.post(
                "/api/v1/articles",
                json=payload,
                headers=auth_headers(user),
            )
            drafts_response = await api_client.get(
                "/api/v1/articles/my/drafts",
                headers=auth_headers(user),
            )

        assert create_response.status_code == 201
        assert create_response.json()["author_id"] == user.id
        assert create_response.json()["tags"][0]["name"] == "fastapi"
        assert drafts_response.status_code == 200
        assert len(drafts_response.json()) == 1
        assert drafts_response.json()[0]["slug"] == "draft-article"

    run_async(_exercise())


def test_articles_list_filters_and_detail_only_expose_published_articles(
    client,
    run_async,
    seed_user,
    auth_headers,
) -> None:
    author = seed_user(email="author-list@example.com", display_name="List Author")

    async def _exercise() -> None:
        async with await client() as api_client:
            published_response = await api_client.post(
                "/api/v1/articles",
                json={
                    "title": "Published FastAPI Guide",
                    "content": "published body",
                    "summary": "published summary",
                    "status": "PUBLISHED",
                    "tags": ["FastAPI", "Docs"],
                },
                headers=auth_headers(author),
            )
            draft_response = await api_client.post(
                "/api/v1/articles",
                json={
                    "title": "Hidden Draft",
                    "content": "draft body",
                    "summary": "draft summary",
                    "status": "DRAFT",
                    "tags": ["Internal"],
                },
                headers=auth_headers(author),
            )

            published_slug = published_response.json()["slug"]
            draft_slug = draft_response.json()["slug"]

            list_response = await api_client.get("/api/v1/articles")
            filtered_response = await api_client.get("/api/v1/articles?tag=fastapi&sort=recent")
            detail_response = await api_client.get(f"/api/v1/articles/{published_slug}")
            draft_detail_response = await api_client.get(f"/api/v1/articles/{draft_slug}")

        assert published_response.status_code == 201
        assert draft_response.status_code == 201

        assert list_response.status_code == 200
        assert [article["slug"] for article in list_response.json()] == [published_slug]

        assert filtered_response.status_code == 200
        assert [article["slug"] for article in filtered_response.json()] == [published_slug]

        assert detail_response.status_code == 200
        assert detail_response.json()["slug"] == published_slug

        assert draft_detail_response.status_code == 404
        assert draft_detail_response.json()["detail"] == "Article not found"

    run_async(_exercise())


def test_article_update_changes_slug_and_rejects_non_author(
    client,
    run_async,
    seed_user,
    auth_headers,
) -> None:
    author = seed_user(email="author-update@example.com", display_name="Update Author")
    reader = seed_user(email="reader-update@example.com", display_name="Reader")

    async def _exercise() -> None:
        async with await client() as api_client:
            create_response = await api_client.post(
                "/api/v1/articles",
                json={
                    "title": "Original Title",
                    "content": "body",
                    "summary": "summary",
                    "status": "PUBLISHED",
                    "tags": ["FastAPI"],
                },
                headers=auth_headers(author),
            )
            original_slug = create_response.json()["slug"]

            forbidden_update = await api_client.patch(
                f"/api/v1/articles/{original_slug}",
                json={"title": "Reader Rewrite"},
                headers=auth_headers(reader),
            )
            update_response = await api_client.patch(
                f"/api/v1/articles/{original_slug}",
                json={
                    "title": "Updated Title",
                    "summary": "updated summary",
                    "tags": ["Platform", "Docs"],
                },
                headers=auth_headers(author),
            )
            updated_slug = update_response.json()["slug"]
            old_slug_response = await api_client.get(f"/api/v1/articles/{original_slug}")
            new_slug_response = await api_client.get(f"/api/v1/articles/{updated_slug}")

        assert create_response.status_code == 201
        assert forbidden_update.status_code == 403
        assert forbidden_update.json()["detail"] == "Insufficient permissions"

        assert update_response.status_code == 200
        assert updated_slug == "updated-title"
        assert update_response.json()["summary"] == "updated summary"
        assert [tag["slug"] for tag in update_response.json()["tags"]] == ["platform", "docs"]

        assert old_slug_response.status_code == 404
        assert new_slug_response.status_code == 200
        assert new_slug_response.json()["slug"] == updated_slug

    run_async(_exercise())


def test_article_archive_hides_public_access_and_admin_can_update_other_users_article(
    client,
    run_async,
    seed_user,
    auth_headers,
) -> None:
    author = seed_user(email="author-archive@example.com", display_name="Archive Author")
    reader = seed_user(email="reader-archive@example.com", display_name="Reader")
    admin = seed_user(email="admin-archive@example.com", display_name="Admin", role=UserRole.ADMIN)

    async def _exercise() -> None:
        async with await client() as api_client:
            create_response = await api_client.post(
                "/api/v1/articles",
                json={
                    "title": "Archive Target",
                    "content": "body",
                    "summary": "summary",
                    "status": "PUBLISHED",
                    "tags": ["FastAPI"],
                },
                headers=auth_headers(author),
            )
            slug = create_response.json()["slug"]

            forbidden_archive = await api_client.delete(
                f"/api/v1/articles/{slug}",
                headers=auth_headers(reader),
            )
            admin_update = await api_client.patch(
                f"/api/v1/articles/{slug}",
                json={"summary": "admin-updated summary"},
                headers=auth_headers(admin),
            )
            archive_response = await api_client.delete(
                f"/api/v1/articles/{slug}",
                headers=auth_headers(author),
            )
            detail_after_archive = await api_client.get(f"/api/v1/articles/{slug}")
            list_after_archive = await api_client.get("/api/v1/articles")

        assert create_response.status_code == 201

        assert forbidden_archive.status_code == 403
        assert forbidden_archive.json()["detail"] == "Insufficient permissions"

        assert admin_update.status_code == 200
        assert admin_update.json()["summary"] == "admin-updated summary"

        assert archive_response.status_code == 200
        assert archive_response.json() == {"message": "Article archived"}

        assert detail_after_archive.status_code == 404
        assert list_after_archive.status_code == 200
        assert list_after_archive.json() == []

    run_async(_exercise())
