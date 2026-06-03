from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from slugify import slugify
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import SessionLocal
from app.models.knowledge import Article, ArticleStatus, Bookmark, Comment, Tag, User, UserRole
from app.services.auth import hash_password


async def get_or_create_user(
    session: AsyncSession,
    *,
    email: str,
    display_name: str,
    role: UserRole,
    bio: str | None,
    password: str,
) -> tuple[User, bool]:
    user = await session.scalar(select(User).where(User.email == email))
    created = user is None
    if user is None:
        user = User(
            email=email,
            password_hash=hash_password(password),
            display_name=display_name,
            role=role,
            bio=bio,
        )
        session.add(user)
        await session.flush()
        return user, created

    user.display_name = display_name
    user.role = role
    user.bio = bio
    return user, created


async def get_or_create_tag(session: AsyncSession, name: str) -> tuple[Tag, bool]:
    normalized = name.strip().lower()
    tag = await session.scalar(select(Tag).where(Tag.name == normalized))
    created = tag is None
    if tag is None:
        tag = Tag(name=normalized, slug=slugify(normalized))
        session.add(tag)
        await session.flush()
    else:
        tag.slug = slugify(normalized)
    return tag, created


async def get_or_create_article(
    session: AsyncSession,
    *,
    title: str,
    content: str,
    summary: str,
    author: User,
    status: ArticleStatus,
    is_featured: bool,
    view_count: int,
    published_at: datetime | None,
    tag_names: list[str],
) -> tuple[Article, bool, int]:
    slug = slugify(title) or "article"
    article = await session.scalar(select(Article).where(Article.slug == slug).options(selectinload(Article.tags)))
    created = article is None
    tags = [await get_or_create_tag(session, tag_name) for tag_name in tag_names]
    resolved_tags = [tag for tag, _ in tags]
    created_tags = sum(int(tag_created) for _, tag_created in tags)

    if article is None:
        article = Article(
            title=title,
            slug=slug,
            content=content,
            summary=summary,
            author_id=author.id,
            status=status,
            is_featured=is_featured,
            view_count=view_count,
            published_at=published_at,
        )
        article.tags = resolved_tags
        session.add(article)
        await session.flush()
        return article, created, created_tags

    article.title = title
    article.content = content
    article.summary = summary
    article.author_id = author.id
    article.status = status
    article.is_featured = is_featured
    article.view_count = view_count
    article.published_at = published_at
    article.tags = resolved_tags
    return article, created, created_tags


async def get_or_create_comment(
    session: AsyncSession,
    *,
    article: Article,
    author: User,
    content: str,
    parent: Comment | None = None,
) -> tuple[Comment, bool]:
    stmt = select(Comment).where(
        Comment.article_id == article.id,
        Comment.author_id == author.id,
        Comment.content == content,
        Comment.parent_id == (parent.id if parent else None),
    )
    comment = await session.scalar(stmt)
    created = comment is None
    if comment is None:
        comment = Comment(
            article_id=article.id,
            author_id=author.id,
            content=content,
            parent_id=parent.id if parent else None,
        )
        session.add(comment)
        await session.flush()
    return comment, created


async def get_or_create_bookmark(
    session: AsyncSession,
    *,
    user: User,
    article: Article,
) -> bool:
    bookmark = await session.scalar(
        select(Bookmark).where(Bookmark.user_id == user.id, Bookmark.article_id == article.id)
    )
    if bookmark is not None:
        return False

    session.add(Bookmark(user_id=user.id, article_id=article.id))
    await session.flush()
    return True


async def seed_database(session: AsyncSession) -> dict[str, int]:
    now = datetime.now(timezone.utc)
    counts = {"users": 0, "tags": 0, "articles": 0, "comments": 0, "bookmarks": 0}

    admin, created = await get_or_create_user(
        session,
        email="admin@example.com",
        display_name="Admin User",
        role=UserRole.ADMIN,
        bio="Platform administrator for the team knowledge base.",
        password="password123",
    )
    counts["users"] += int(created)

    author, created = await get_or_create_user(
        session,
        email="author@example.com",
        display_name="Docs Author",
        role=UserRole.MEMBER,
        bio="Writes process docs and troubleshooting guides.",
        password="password123",
    )
    counts["users"] += int(created)

    reader, created = await get_or_create_user(
        session,
        email="reader@example.com",
        display_name="Curious Reader",
        role=UserRole.MEMBER,
        bio="Bookmarks useful internal knowledge.",
        password="password123",
    )
    counts["users"] += int(created)

    article_specs = [
        {
            "title": "FastAPI Deployment Checklist",
            "content": (
                "1. Run migrations.\n"
                "2. Verify Redis connectivity.\n"
                "3. Confirm JWT configuration.\n"
                "4. Check health endpoints before rollout."
            ),
            "summary": "Checklist for shipping the FastAPI service into a local container environment.",
            "author": author,
            "status": ArticleStatus.PUBLISHED,
            "is_featured": True,
            "view_count": 42,
            "published_at": now - timedelta(days=3),
            "tag_names": ["fastapi", "deployment", "backend"],
        },
        {
            "title": "PostgreSQL Troubleshooting Notes",
            "content": (
                "When the API fails on startup, inspect Alembic logs first.\n"
                "Common issues include enum drift, stale volumes, and bad connection strings."
            ),
            "summary": "Operational notes for diagnosing local PostgreSQL startup and migration failures.",
            "author": admin,
            "status": ArticleStatus.PUBLISHED,
            "is_featured": False,
            "view_count": 18,
            "published_at": now - timedelta(days=1),
            "tag_names": ["postgresql", "debugging", "ops"],
        },
        {
            "title": "Redis Cache Invalidation Draft",
            "content": "Pending review: document cache-key strategy and invalidation rules for article listings.",
            "summary": "Internal draft about cache invalidation strategy.",
            "author": author,
            "status": ArticleStatus.DRAFT,
            "is_featured": False,
            "view_count": 0,
            "published_at": None,
            "tag_names": ["redis", "caching"],
        },
    ]

    articles: dict[str, Article] = {}
    for spec in article_specs:
        article, created, created_tags = await get_or_create_article(session, **spec)
        articles[article.slug] = article
        counts["articles"] += int(created)
        counts["tags"] += created_tags

    top_level, created = await get_or_create_comment(
        session,
        article=articles["fastapi-deployment-checklist"],
        author=reader,
        content="This checklist helped me verify my local stack.",
    )
    counts["comments"] += int(created)

    reply, created = await get_or_create_comment(
        session,
        article=articles["fastapi-deployment-checklist"],
        author=author,
        content="Good catch. I will extend it with rollback steps.",
        parent=top_level,
    )
    del reply
    counts["comments"] += int(created)

    counts["bookmarks"] += int(
        await get_or_create_bookmark(
            session,
            user=reader,
            article=articles["fastapi-deployment-checklist"],
        )
    )
    counts["bookmarks"] += int(
        await get_or_create_bookmark(
            session,
            user=admin,
            article=articles["postgresql-troubleshooting-notes"],
        )
    )

    await session.commit()
    return counts


async def main() -> None:
    async with SessionLocal() as session:
        counts = await seed_database(session)

    print("Seed complete")
    print("Login password for seeded users: password123")
    for key, value in counts.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    asyncio.run(main())
