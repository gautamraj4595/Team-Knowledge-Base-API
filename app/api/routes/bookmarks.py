from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.models.knowledge import Article, ArticleStatus, Bookmark, User
from app.schemas.articles import ArticleListItem, BookmarkToggleResponse
from app.services.articles import find_bookmark, get_article_for_detail, integrity_error_matches
from app.services.auth import get_current_user
from app.services.cache import CacheService, get_cache_service

router = APIRouter()
ARTICLE_SLUG_PATH = Path(description="Unique article slug.", examples=["fastapi-deployment-checklist"])


@router.get(
    "/my",
    response_model=list[ArticleListItem],
    summary="List current user's bookmarks",
    description="Returns published articles bookmarked by the authenticated user, most recent first.",
    response_description="List of bookmarked published articles.",
    responses={
        200: {"description": "Bookmarks returned successfully."},
        401: {"description": "Bearer token is missing or invalid."},
    },
)
async def list_my_bookmarks(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> list[Article]:
    stmt = (
        select(Article)
        .join(Bookmark, Bookmark.article_id == Article.id)
        .where(Bookmark.user_id == current_user.id, Article.status == ArticleStatus.PUBLISHED)
        .order_by(desc(Bookmark.created_at))
    )
    return (await session.scalars(stmt)).all()


@router.post(
    "/articles/{slug}",
    response_model=BookmarkToggleResponse,
    summary="Toggle bookmark for an article",
    description="Adds the article to the authenticated user's bookmarks if absent, otherwise removes it.",
    response_description="Bookmark state after the toggle.",
    responses={
        200: {"description": "Bookmark state toggled successfully."},
        401: {"description": "Bearer token is missing or invalid."},
        404: {"description": "Published article was not found."},
        409: {"description": "Write conflict occurred while saving changes."},
        422: {"description": "Request validation failed."},
    },
)
async def toggle_bookmark(
    slug: str = ARTICLE_SLUG_PATH,
    session: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
    current_user: User = Depends(get_current_user),
) -> BookmarkToggleResponse:
    article = await get_article_for_detail(session, slug)
    if article.status != ArticleStatus.PUBLISHED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")

    bookmark = await find_bookmark(session, current_user.id, article.id)
    if bookmark is not None:
        await session.delete(bookmark)
        await session.commit()
        await cache.delete(cache.detail_key(slug))
        return BookmarkToggleResponse(bookmarked=False)

    session.add(Bookmark(user_id=current_user.id, article_id=article.id))
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if not integrity_error_matches(exc, "uq_bookmarks_user_article", "bookmarks.user_id", "bookmarks.article_id"):
            raise
    await cache.delete(cache.detail_key(slug))
    return BookmarkToggleResponse(bookmarked=True)
