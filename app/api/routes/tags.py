from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from slugify import slugify
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.models.knowledge import Article, ArticleStatus, Tag, User
from app.schemas.tags import TagArticleListItem, TagCreate, TagRead, TagWithCount
from app.services.articles import integrity_error_matches, tag_counts
from app.services.cache import CacheService, get_cache_service
from app.services.auth import require_admin

router = APIRouter()

TAG_SLUG_PATH = Path(description="Tag slug.", examples=["fastapi"])


@router.get(
    "",
    response_model=list[TagWithCount],
    summary="List tags",
    description="Returns tags along with counts of published articles using each tag.",
    response_description="List of tags with published article counts.",
)
async def list_tags(
    session: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
) -> list[dict]:
    key = cache.tags_key()
    cached = await cache.get_json(key)
    if cached is not None:
        return cached

    payload = await tag_counts(session)
    await cache.set_json(key, payload, ttl_seconds=900)
    return payload


@router.post(
    "",
    response_model=TagRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a tag",
    description="Creates a normalized tag. Admin access is required.",
    response_description="Created tag.",
    responses={
        201: {"description": "Tag created successfully."},
        401: {"description": "Bearer token is missing or invalid."},
        403: {"description": "Admin access is required."},
        409: {"description": "Tag already exists."},
        422: {"description": "Request validation failed."},
    },
)
async def create_tag(
    payload: TagCreate,
    session: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
    admin_user: User = Depends(require_admin),
) -> Tag:
    del admin_user
    normalized = payload.name.strip().lower()
    if not normalized:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Tag name is required")

    existing = await session.scalar(select(Tag).where(Tag.name == normalized))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tag already exists")

    tag = Tag(name=normalized, slug=slugify(normalized))
    session.add(tag)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if integrity_error_matches(exc, "ix_tags_name", "tags.name", "ix_tags_slug", "tags.slug"):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tag already exists") from exc
        raise
    await session.refresh(tag)
    await cache.delete(cache.tags_key())
    return tag


@router.get(
    "/{slug}/articles",
    response_model=list[TagArticleListItem],
    summary="List articles by tag",
    description="Returns paginated published articles associated with the given tag slug.",
    response_description="List of published articles for the tag.",
)
async def list_articles_by_tag(
    slug: str = TAG_SLUG_PATH,
    page: int = Query(default=1, ge=1, description="Page number starting from 1."),
    page_size: int = Query(default=10, ge=1, le=100, description="Number of articles returned per page."),
    session: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
) -> list[Article]:
    cache_key = cache.list_key({"page": page, "page_size": page_size, "tag_slug": slug, "scope": "tags"})
    cached = await cache.get_json(cache_key)
    if cached is not None:
        return cached

    stmt = (
        select(Article)
        .join(Article.tags)
        .where(Tag.slug == slug, Article.status == ArticleStatus.PUBLISHED)
        .order_by(desc(Article.is_featured), desc(Article.published_at), desc(Article.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    articles = (await session.scalars(stmt)).all()
    await cache.set_json(cache_key, articles, ttl_seconds=300)
    return articles
