from __future__ import annotations

from app.models.knowledge import UserRole


def test_comments_bookmarks_tags_and_admin_endpoints(
    client,
    run_async,
    seed_user,
    auth_headers,
) -> None:
    author = seed_user(email="author@example.com", display_name="Author")
    reader = seed_user(email="reader@example.com", display_name="Reader")
    admin = seed_user(email="admin@example.com", display_name="Admin", role=UserRole.ADMIN)

    async def _exercise() -> None:
        async with await client() as api_client:
            create_response = await api_client.post(
                "/api/v1/articles",
                json={
                    "title": "Published Article",
                    "content": "Detailed body",
                    "summary": "Summary",
                    "status": "PUBLISHED",
                    "tags": ["FastAPI", "Docs"],
                },
                headers=auth_headers(author),
            )
            slug = create_response.json()["slug"]

            top_level_comment = await api_client.post(
                f"/api/v1/comments/articles/{slug}",
                json={"content": "Top level"},
                headers=auth_headers(reader),
            )
            reply_comment = await api_client.post(
                f"/api/v1/comments/articles/{slug}",
                json={"content": "Reply", "parent_id": top_level_comment.json()["id"]},
                headers=auth_headers(author),
            )
            article_detail_first = await api_client.get(f"/api/v1/articles/{slug}")
            article_detail_second = await api_client.get(f"/api/v1/articles/{slug}")
            comments_response = await api_client.get(f"/api/v1/comments/articles/{slug}")

            bookmark_add = await api_client.post(
                f"/api/v1/bookmarks/articles/{slug}",
                headers=auth_headers(reader),
            )
            bookmarks_response = await api_client.get(
                "/api/v1/bookmarks/my",
                headers=auth_headers(reader),
            )
            bookmark_remove = await api_client.post(
                f"/api/v1/bookmarks/articles/{slug}",
                headers=auth_headers(reader),
            )

            tags_response = await api_client.get("/api/v1/tags")
            tagged_articles = await api_client.get("/api/v1/tags/fastapi/articles")
            new_tag = await api_client.post(
                "/api/v1/tags",
                json={"name": "Platform"},
                headers=auth_headers(admin),
            )

            feature_response = await api_client.patch(
                f"/api/v1/admin/articles/{slug}/feature",
                headers=auth_headers(admin),
            )
            users_response = await api_client.get(
                "/api/v1/admin/users",
                headers=auth_headers(admin),
            )
            role_response = await api_client.patch(
                f"/api/v1/admin/users/{reader.id}/role",
                json={"role": "ADMIN"},
                headers=auth_headers(admin),
            )
            delete_comment = await api_client.delete(
                f"/api/v1/comments/articles/{slug}/{top_level_comment.json()['id']}",
                headers=auth_headers(admin),
            )

        assert create_response.status_code == 201
        assert top_level_comment.status_code == 201
        assert reply_comment.status_code == 201
        assert article_detail_first.status_code == 200
        assert article_detail_second.status_code == 200
        assert article_detail_second.json()["comments"][0]["replies"][0]["content"] == "Reply"
        assert comments_response.status_code == 200
        assert len(comments_response.json()) == 1
        assert comments_response.json()[0]["replies"][0]["content"] == "Reply"

        assert bookmark_add.status_code == 200
        assert bookmark_add.json() == {"bookmarked": True}
        assert bookmarks_response.status_code == 200
        assert bookmarks_response.json()[0]["slug"] == slug
        assert bookmark_remove.status_code == 200
        assert bookmark_remove.json() == {"bookmarked": False}

        assert tags_response.status_code == 200
        assert any(tag["slug"] == "fastapi" for tag in tags_response.json())
        assert tagged_articles.status_code == 200
        assert tagged_articles.json()[0]["slug"] == slug
        assert new_tag.status_code == 201
        assert new_tag.json()["slug"] == "platform"

        assert feature_response.status_code == 200
        assert feature_response.json()["is_featured"] is True
        assert users_response.status_code == 200
        assert len(users_response.json()) == 3
        assert role_response.status_code == 200
        assert role_response.json()["role"] == "ADMIN"
        assert delete_comment.status_code == 200

    run_async(_exercise())
