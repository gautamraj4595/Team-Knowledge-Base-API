from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_db_session
from app.models.knowledge import ArticleStatus, Comment, User
from app.schemas.comments import CommentCreate, CommentRead
from app.schemas.common import MessageResponse
from app.services.articles import ensure_comment_delete_access, get_article_for_detail
from app.services.auth import get_current_user
from app.services.cache import CacheService, get_cache_service

router = APIRouter()

ARTICLE_SLUG_PATH = Path(description="Unique article slug.", examples=["fastapi-deployment-checklist"])
COMMENT_ID_PATH = Path(description="Comment identifier.", examples=[101])

COMMON_COMMENT_RESPONSES = {
    401: {"description": "Authentication is required."},
    403: {"description": "Authenticated user does not have permission for this action."},
    404: {"description": "Requested article or related resource was not found."},
    422: {"description": "Request validation failed."},
}


@router.post(
    "/articles/{slug}",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a comment",
    description="Adds a top-level comment or a single-level reply to a published article.",
    response_description="Created comment.",
    responses={201: {"description": "Comment created successfully."}, **COMMON_COMMENT_RESPONSES},
)
async def create_comment(
    payload: CommentCreate,
    slug: str = ARTICLE_SLUG_PATH,
    session: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
    current_user: User = Depends(get_current_user),
) -> Comment:
    article = await get_article_for_detail(session, slug)
    if article.status != ArticleStatus.PUBLISHED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")

    if payload.parent_id is not None:
        parent = await session.get(Comment, payload.parent_id)
        if parent is None or parent.article_id != article.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent comment not found")
        if parent.parent_id is not None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Replies to replies are not allowed",
            )

    comment = Comment(
        content=payload.content,
        article_id=article.id,
        author_id=current_user.id,
        parent_id=payload.parent_id,
    )
    session.add(comment)
    await session.commit()
    await cache.delete(cache.detail_key(slug))
    return await session.scalar(
        select(Comment)
        .where(Comment.id == comment.id)
        .options(selectinload(Comment.author), selectinload(Comment.replies))
    )


@router.get(
    "/articles/{slug}",
    response_model=list[CommentRead],
    summary="List article comments",
    description="Returns top-level comments for a published article with nested direct replies.",
    response_description="List of comments for the article.",
    responses={
        200: {"description": "Comments returned successfully."},
        404: {"description": "Published article was not found."},
    },
)
async def list_comments(
    slug: str = ARTICLE_SLUG_PATH,
    session: AsyncSession = Depends(get_db_session),
) -> list[Comment]:
    article = await get_article_for_detail(session, slug)
    if article.status != ArticleStatus.PUBLISHED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")
    return article.comments


@router.delete(
    "/articles/{slug}/{comment_id}",
    response_model=MessageResponse,
    summary="Delete a comment",
    description="Deletes a comment when performed by its author or an admin user.",
    response_description="Deletion result message.",
    responses={200: {"description": "Comment deleted successfully."}, **COMMON_COMMENT_RESPONSES},
)
async def delete_comment(
    slug: str = ARTICLE_SLUG_PATH,
    comment_id: int = COMMENT_ID_PATH,
    session: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
    current_user: User = Depends(get_current_user),
) -> MessageResponse:
    article = await get_article_for_detail(session, slug)
    comment = await session.get(Comment, comment_id)
    if comment is None or comment.article_id != article.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found")
    ensure_comment_delete_access(comment, current_user)
    await session.delete(comment)
    await session.commit()
    await cache.delete(cache.detail_key(article.slug))
    return MessageResponse(message="Comment deleted")
