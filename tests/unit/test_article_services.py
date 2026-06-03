from __future__ import annotations

from datetime import timezone

import pytest
from fastapi import HTTPException

from app.models.knowledge import Article, ArticleStatus, Comment, User, UserRole
from app.services.articles import (
    build_comment_tree,
    build_unique_article_slug,
    ensure_article_write_access,
    maybe_set_published_at,
)


def test_build_comment_tree_groups_replies_under_parent() -> None:
    parent = Comment(id=1, content="Parent", article_id=1, author_id=1, parent_id=None)
    reply = Comment(id=2, content="Reply", article_id=1, author_id=2, parent_id=1)
    sibling = Comment(id=3, content="Sibling", article_id=1, author_id=3, parent_id=None)

    tree = build_comment_tree([reply, sibling, parent])

    assert [comment.id for comment in tree] == [3, 1]
    assert [comment.id for comment in parent.replies] == [2]


def test_maybe_set_published_at_only_sets_timestamp_once() -> None:
    article = Article(
        title="Release Notes",
        slug="release-notes",
        content="content",
        author_id=1,
        status=ArticleStatus.DRAFT,
    )

    maybe_set_published_at(article, ArticleStatus.PUBLISHED)
    first_timestamp = article.published_at
    maybe_set_published_at(article, ArticleStatus.PUBLISHED)

    assert first_timestamp is not None
    assert first_timestamp.tzinfo == timezone.utc
    assert article.published_at == first_timestamp


def test_ensure_article_write_access_rejects_non_author_non_admin() -> None:
    article = Article(title="Access", slug="access", content="body", author_id=1, status=ArticleStatus.DRAFT)
    acting_user = User(
        id=2,
        email="reader@example.com",
        password_hash="hashed",
        display_name="Reader",
        role=UserRole.MEMBER,
    )

    with pytest.raises(HTTPException) as exc:
        ensure_article_write_access(article, acting_user)

    assert exc.value.status_code == 403


def test_build_unique_article_slug_appends_suffix_for_duplicates(
    db_session_factory,
    run_async,
) -> None:
    async def _exercise() -> None:
        async with db_session_factory() as session:
            session.add(
                User(
                    id=1,
                    email="author@example.com",
                    password_hash="hashed",
                    display_name="Author",
                    role=UserRole.MEMBER,
                )
            )
            await session.flush()
            session.add_all(
                [
                    Article(title="FastAPI", slug="fastapi", content="one", author_id=1),
                    Article(title="FastAPI 2", slug="fastapi-2", content="two", author_id=1),
                ]
            )
            await session.commit()

            slug = await build_unique_article_slug(session, "FastAPI")

            assert slug == "fastapi-3"

    run_async(_exercise())
