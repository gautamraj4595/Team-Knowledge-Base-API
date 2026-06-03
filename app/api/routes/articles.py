from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Path, Query, status
from sqlalchemy import Select, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionLocal, get_db_session
from app.models.knowledge import Article, ArticleStatus, Tag, User
from app.schemas.articles import ArticleCreate, ArticleListItem, ArticleRead, ArticleUpdate
from app.schemas.common import MessageResponse
from app.services.articles import (
    build_unique_article_slug,
    ensure_article_write_access,
    get_article_for_detail,
    get_or_create_tags,
    integrity_error_matches,
    increment_article_view_count,
    maybe_set_published_at,
)
from app.services.auth import get_current_user
from app.services.cache import CacheService, get_cache_service

router = APIRouter()

ARTICLE_SLUG_PATH = Path(description="Unique article slug.", examples=["fastapi-deployment-checklist"])

COMMON_ARTICLE_RESPONSES = {
    401: {"description": "Authentication is required."},
    403: {"description": "Authenticated user does not have permission for this action."},
    404: {"description": "Requested article or related resource was not found."},
    409: {"description": "Write conflict occurred while saving changes."},
    422: {"description": "Request validation failed."},
}


def apply_article_sort(stmt: Select[tuple[Article]], sort: str) -> Select[tuple[Article]]:
    if sort == "popular":
        return stmt.order_by(desc(Article.view_count), desc(Article.published_at), desc(Article.created_at))
    if sort == "recent":
        return stmt.order_by(desc(Article.published_at), desc(Article.created_at))
    return stmt.order_by(desc(Article.is_featured), desc(Article.published_at), desc(Article.created_at))


@router.get(
    "",
    response_model=list[ArticleListItem],
    summary="List published articles",
    description="Returns paginated published articles with optional tag filtering and sort order selection.",
    response_description="List of published articles.",
)
async def list_articles(
    page: int = Query(default=1, ge=1, description="Page number starting from 1."),
    page_size: int = Query(default=10, ge=1, le=100, description="Number of articles returned per page."),
    tag: str | None = Query(default=None, description="Normalized tag name to filter by.", examples=["fastapi"]),
    sort: Literal["featured", "recent", "popular"] = Query(
        default="featured",
        description="Sort mode for published articles.",
    ),
    session: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
) -> list[Article]:
    cache_key = cache.list_key({"page": page, "page_size": page_size, "tag": tag or "", "sort": sort})
    cached = await cache.get_json(cache_key)
    if cached is not None:
        return cached

    stmt = select(Article).where(Article.status == ArticleStatus.PUBLISHED)
    if tag:
        stmt = stmt.join(Article.tags).where(Tag.name == tag.lower())
    stmt = apply_article_sort(stmt, sort)
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    articles = (await session.scalars(stmt)).all()

    await cache.set_json(cache_key, articles, ttl_seconds=300)
    return articles


@router.get(
    "/my/drafts",
    response_model=list[ArticleListItem],
    summary="List current user's drafts",
    description="Returns draft articles owned by the authenticated user.",
    response_description="List of the user's draft articles.",
    responses={
        200: {"description": "Drafts returned successfully."},
        401: {"description": "Bearer token is missing or invalid."},
    },
)
async def list_my_drafts(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> list[Article]:
    stmt = (
        select(Article)
        .where(Article.author_id == current_user.id, Article.status == ArticleStatus.DRAFT)
        .order_by(desc(Article.updated_at))
    )
    return (await session.scalars(stmt)).all()


@router.post(
    "",
    response_model=ArticleRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an article",
    description="Creates a new draft or published article for the authenticated user.",
    response_description="Created article.",
    responses={201: {"description": "Article created successfully."}, **COMMON_ARTICLE_RESPONSES},
)
async def create_article(
    payload: ArticleCreate,
    session: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
    current_user: User = Depends(get_current_user),
) -> Article:
    for _ in range(3):
        article = Article(
            title=payload.title,
            slug=await build_unique_article_slug(session, payload.title),
            content=payload.content,
            author_id=current_user.id,
            summary=payload.summary,
            status=payload.status,
        )
        maybe_set_published_at(article, payload.status)
        article.tags = await get_or_create_tags(session, payload.tags)
        session.add(article)
        try:
            await session.commit()
            await cache.invalidate_article_lists()
            await cache.delete(cache.tags_key())
            return await get_article_for_detail(session, article.slug, include_archived=True)
        except IntegrityError as exc:
            await session.rollback()
            if integrity_error_matches(
                exc,
                "ix_articles_slug",
                "articles.slug",
                "ix_tags_name",
                "tags.name",
                "ix_tags_slug",
                "tags.slug",
            ):
                continue
            raise

    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Could not create article, please retry")


@router.get(
    "/{slug}",
    response_model=ArticleRead,
    summary="Get article details",
    description="Returns a published article with author, tags, and threaded comments.",
    response_description="Article detail payload.",
    responses={
        200: {"description": "Article returned successfully."},
        404: {"description": "Published article was not found."},
    },
)
async def get_article(
    background_tasks: BackgroundTasks,
    slug: str = ARTICLE_SLUG_PATH,
    session: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
) -> Article | dict:
    key = cache.detail_key(slug)
    cached = await cache.get_json(key)
    if cached is not None:
        article_id = cached["id"]
        background_tasks.add_task(increment_article_view_count, article_id, SessionLocal)
        return cached

    article = await get_article_for_detail(session, slug)
    if article.status != ArticleStatus.PUBLISHED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")

    payload = ArticleRead.model_validate(article).model_dump(mode="json")
    await cache.set_json(key, payload, ttl_seconds=600)
    background_tasks.add_task(increment_article_view_count, article.id, SessionLocal)
    return article


@router.patch(
    "/{slug}",
    response_model=ArticleRead,
    summary="Update an article",
    description="Updates an article owned by the authenticated user. Admins can update any article.",
    response_description="Updated article.",
    responses={200: {"description": "Article updated successfully."}, **COMMON_ARTICLE_RESPONSES},
)
async def update_article(
    payload: ArticleUpdate,
    slug: str = ARTICLE_SLUG_PATH,
    session: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
    current_user: User = Depends(get_current_user),
) -> Article:
    for _ in range(3):
        article = await get_article_for_detail(session, slug, include_archived=True)
        ensure_article_write_access(article, current_user)

        updates = payload.model_dump(exclude_unset=True)
        tags = updates.pop("tags", None)

        if "title" in updates and updates["title"] and updates["title"] != article.title:
            article.title = updates["title"]
            article.slug = await build_unique_article_slug(session, article.title, article.id)
        for field, value in updates.items():
            setattr(article, field, value)
        maybe_set_published_at(article, payload.status)
        if tags is not None:
            article.tags = await get_or_create_tags(session, tags)

        try:
            await session.commit()
            await cache.invalidate_article_lists()
            await cache.delete(cache.detail_key(article.slug), cache.tags_key(), cache.detail_key(slug))
            return await get_article_for_detail(session, article.slug, include_archived=True)
        except IntegrityError as exc:
            await session.rollback()
            if integrity_error_matches(
                exc,
                "ix_articles_slug",
                "articles.slug",
                "ix_tags_name",
                "tags.name",
                "ix_tags_slug",
                "tags.slug",
            ):
                continue
            raise

    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Could not update article, please retry")


@router.delete(
    "/{slug}",
    response_model=MessageResponse,
    summary="Archive an article",
    description="Archives an article owned by the authenticated user. Admins can archive any article.",
    response_description="Archive result message.",
    responses={200: {"description": "Article archived successfully."}, **COMMON_ARTICLE_RESPONSES},
)
async def archive_article(
    slug: str = ARTICLE_SLUG_PATH,
    session: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
    current_user: User = Depends(get_current_user),
) -> MessageResponse:
    article = await get_article_for_detail(session, slug, include_archived=True)
    ensure_article_write_access(article, current_user)

    article.status = ArticleStatus.ARCHIVED
    await session.commit()
    await cache.invalidate_article_lists()
    await cache.delete(cache.detail_key(slug), cache.tags_key())
    return MessageResponse(message="Article archived")
