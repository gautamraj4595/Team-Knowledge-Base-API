from __future__ import annotations

from sqlalchemy import select

from app.models.knowledge import Article, Bookmark, Comment, Tag, User
from app.seed import seed_database


def test_seed_database_is_idempotent(db_session_factory, run_async) -> None:
    async def _exercise() -> None:
        async with db_session_factory() as session:
            first_counts = await seed_database(session)

        async with db_session_factory() as session:
            second_counts = await seed_database(session)

        async with db_session_factory() as session:
            users = (await session.scalars(select(User))).all()
            tags = (await session.scalars(select(Tag))).all()
            articles = (await session.scalars(select(Article))).all()
            comments = (await session.scalars(select(Comment))).all()
            bookmarks = (await session.scalars(select(Bookmark))).all()

        assert first_counts == {
            "users": 3,
            "tags": 8,
            "articles": 3,
            "comments": 2,
            "bookmarks": 2,
        }
        assert second_counts == {
            "users": 0,
            "tags": 0,
            "articles": 0,
            "comments": 0,
            "bookmarks": 0,
        }
        assert len(users) == 3
        assert len(tags) == 8
        assert len(articles) == 3
        assert len(comments) == 2
        assert len(bookmarks) == 2

    run_async(_exercise())
