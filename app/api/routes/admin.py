from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.models.knowledge import Article, User, UserRole
from app.schemas.articles import ArticleRead
from app.schemas.users import UserRead
from app.services.articles import get_article_for_detail
from app.services.auth import require_admin
from app.services.cache import CacheService, get_cache_service

router = APIRouter()


class RoleUpdateRequest(BaseModel):
    role: UserRole = Field(description="New role to assign to the user.")


USER_ID_PATH = Path(description="User identifier.", examples=[7])
ARTICLE_SLUG_PATH = Path(description="Unique article slug.", examples=["fastapi-deployment-checklist"])


@router.get(
    "/users",
    response_model=list[UserRead],
    summary="List users",
    description="Returns all users in reverse chronological order. Admin access is required.",
    response_description="List of users.",
    responses={
        200: {"description": "Users returned successfully."},
        401: {"description": "Bearer token is missing or invalid."},
        403: {"description": "Admin access is required."},
    },
)
async def list_users(
    session: AsyncSession = Depends(get_db_session),
    admin_user: User = Depends(require_admin),
) -> list[User]:
    del admin_user
    return (await session.scalars(select(User).order_by(User.created_at.desc()))).all()


@router.patch(
    "/users/{user_id}/role",
    response_model=UserRead,
    summary="Change a user's role",
    description="Updates the role for a target user. Admin access is required.",
    response_description="Updated user profile.",
    responses={
        200: {"description": "User role updated successfully."},
        401: {"description": "Bearer token is missing or invalid."},
        403: {"description": "Admin access is required."},
        404: {"description": "Target user was not found."},
        422: {"description": "Request validation failed."},
    },
)
async def change_user_role(
    payload: RoleUpdateRequest,
    user_id: int = USER_ID_PATH,
    session: AsyncSession = Depends(get_db_session),
    admin_user: User = Depends(require_admin),
) -> User:
    del admin_user
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    user.role = payload.role
    await session.commit()
    await session.refresh(user)
    return user


@router.patch(
    "/articles/{slug}/feature",
    response_model=ArticleRead,
    summary="Toggle featured status for an article",
    description="Flips the featured flag for an article. Admin access is required.",
    response_description="Updated article after feature toggle.",
    responses={
        200: {"description": "Featured status toggled successfully."},
        401: {"description": "Bearer token is missing or invalid."},
        403: {"description": "Admin access is required."},
        404: {"description": "Target article was not found."},
    },
)
async def toggle_featured_status(
    slug: str = ARTICLE_SLUG_PATH,
    session: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
    admin_user: User = Depends(require_admin),
) -> Article:
    del admin_user
    article = await session.scalar(select(Article).where(Article.slug == slug))
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")
    article.is_featured = not article.is_featured
    await session.commit()
    await cache.invalidate_article_lists()
    await cache.delete(cache.detail_key(slug))
    return await get_article_for_detail(session, slug, include_archived=True)
