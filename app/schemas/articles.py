from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.models.knowledge import ArticleStatus
from app.schemas.comments import CommentRead
from app.schemas.common import ORMModel
from app.schemas.tags import TagRead
from app.schemas.users import UserRead


class ArticleCreate(BaseModel):
    title: str = Field(description="Article title. Slug is derived from this value.", examples=["FastAPI Deployment Checklist"])
    content: str = Field(description="Full article body content.", examples=["Step 1: Prepare environment variables..."])
    summary: Optional[str] = Field(
        default=None,
        max_length=280,
        description="Short article summary used in lists and previews.",
        examples=["A concise checklist for deploying FastAPI services reliably."],
    )
    status: ArticleStatus = Field(default=ArticleStatus.DRAFT, description="Initial article status.")
    tags: list[str] = Field(
        default_factory=list,
        description="Tag names to attach to the article. New tags are created automatically where allowed.",
        examples=[["fastapi", "deployment"]],
    )


class ArticleUpdate(BaseModel):
    title: Optional[str] = Field(default=None, description="New title for the article.", examples=["FastAPI Production Checklist"])
    content: Optional[str] = Field(default=None, description="Updated article body content.")
    summary: Optional[str] = Field(
        default=None,
        max_length=280,
        description="Updated short article summary.",
        examples=["Operational checks for production FastAPI deployments."],
    )
    status: Optional[ArticleStatus] = Field(default=None, description="Updated article status.")
    tags: Optional[list[str]] = Field(default=None, description="Replacement set of tag names.", examples=[["ops", "fastapi"]])


class ArticleListItem(ORMModel):
    id: int = Field(description="Article identifier.", examples=[42])
    title: str = Field(description="Article title.", examples=["FastAPI Deployment Checklist"])
    slug: str = Field(description="URL-safe article slug.", examples=["fastapi-deployment-checklist"])
    summary: Optional[str] = Field(default=None, description="Short article summary.")
    status: ArticleStatus = Field(description="Current publication status.")
    is_featured: bool = Field(description="Whether the article is featured in default listings.", examples=[False])
    view_count: int = Field(description="Number of article detail views recorded.", examples=[128])
    published_at: Optional[datetime] = Field(default=None, description="Publication timestamp in UTC.")
    created_at: datetime = Field(description="Creation timestamp in UTC.")
    updated_at: datetime = Field(description="Last update timestamp in UTC.")


class ArticleRead(ArticleListItem):
    content: str = Field(description="Full article body content.")
    author_id: int = Field(description="Identifier of the article author.", examples=[7])
    author: Optional[UserRead] = Field(default=None, description="Expanded author details when available.")
    tags: list[TagRead] = Field(default_factory=list, description="Tags attached to the article.")
    comments: list[CommentRead] = Field(default_factory=list, description="Top-level comments with nested replies.")


class BookmarkToggleResponse(BaseModel):
    bookmarked: bool = Field(description="Current bookmark state after the toggle operation.", examples=[True])
