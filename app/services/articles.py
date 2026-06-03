from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from slugify import slugify
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.knowledge import Article, ArticleStatus, Bookmark, Comment, Tag, User, UserRole


async def get_user_or_404(session: AsyncSession, user_id: int) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


def ensure_article_write_access(article: Article, acting_user: User) -> None:
    if article.author_id != acting_user.id and acting_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")


def ensure_comment_delete_access(comment: Comment, acting_user: User) -> None:
    if comment.author_id != acting_user.id and acting_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")


async def build_unique_article_slug(session: AsyncSession, title: str, article_id: int | None = None) -> str:
    base_slug = slugify(title) or "article"
    slug = base_slug
    suffix = 2
    while True:
        stmt = select(Article.id).where(Article.slug == slug)
        if article_id is not None:
            stmt = stmt.where(Article.id != article_id)
        existing = await session.scalar(stmt)
        if existing is None:
            return slug
        slug = f"{base_slug}-{suffix}"
        suffix += 1


async def get_or_create_tags(session: AsyncSession, names: list[str]) -> list[Tag]:
    normalized = []
    for name in names:
        cleaned = name.strip().lower()
        if cleaned and cleaned not in normalized:
            normalized.append(cleaned)
    if not normalized:
        return []

    existing_tags = {
        tag.name: tag
        for tag in (
            await session.scalars(select(Tag).where(Tag.name.in_(normalized)))
        ).all()
    }

    tags: list[Tag] = []
    for name in normalized:
        tag = existing_tags.get(name)
        if tag is None:
            tag = Tag(name=name, slug=slugify(name))
            session.add(tag)
            await session.flush()
        tags.append(tag)
    return tags


def maybe_set_published_at(article: Article, next_status: ArticleStatus | None) -> None:
    if next_status == ArticleStatus.PUBLISHED and article.published_at is None:
        article.published_at = datetime.now(timezone.utc)


def build_comment_tree(comments: list[Comment]) -> list[Comment]:
    by_id = {comment.id: comment for comment in comments}
    top_level: list[Comment] = []
    for comment in comments:
        comment.replies = []
    for comment in comments:
        if comment.parent_id is None:
            top_level.append(comment)
            continue
        parent = by_id.get(comment.parent_id)
        if parent is not None:
            parent.replies.append(comment)
    return top_level


async def get_article_for_detail(session: AsyncSession, slug: str, include_archived: bool = False) -> Article:
    stmt = (
        select(Article)
        .where(Article.slug == slug)
        .options(
            selectinload(Article.author),
            selectinload(Article.tags),
            selectinload(Article.comments).selectinload(Comment.author),
            selectinload(Article.comments).selectinload(Comment.replies).selectinload(Comment.author),
        )
    )
    if not include_archived:
        stmt = stmt.where(Article.status != ArticleStatus.ARCHIVED)
    article = await session.scalar(stmt)
    if article is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")
    article.comments = build_comment_tree(sorted(article.comments, key=lambda item: item.created_at))
    return article


async def increment_article_view_count(article_id: int, session_factory) -> None:
    async with session_factory() as session:
        await session.execute(
            update(Article).where(Article.id == article_id).values(view_count=Article.view_count + 1)
        )
        await session.commit()


async def tag_counts(session: AsyncSession) -> list[dict[str, int | str]]:
    rows = await session.execute(
        select(Tag.id, Tag.name, Tag.slug, func.count(Article.id))
        .select_from(Tag)
        .outerjoin(Tag.articles.and_(Article.status == ArticleStatus.PUBLISHED))
        .group_by(Tag.id)
        .order_by(Tag.name.asc())
    )
    return [
        {"id": tag_id, "name": name, "slug": slug, "article_count": article_count}
        for tag_id, name, slug, article_count in rows.all()
    ]


async def find_bookmark(session: AsyncSession, user_id: int, article_id: int) -> Bookmark | None:
    return await session.scalar(
        select(Bookmark).where(Bookmark.user_id == user_id, Bookmark.article_id == article_id)
    )


def integrity_error_matches(exc: IntegrityError, *hints: str) -> bool:
    message = str(getattr(exc, "orig", exc)).lower()
    return any(hint.lower() in message for hint in hints)
