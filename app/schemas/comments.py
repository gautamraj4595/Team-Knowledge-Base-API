from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel
from app.schemas.users import UserRead


class CommentCreate(BaseModel):
    content: str = Field(description="Comment body text.", examples=["This deployment note saved us time."])
    parent_id: Optional[int] = Field(
        default=None,
        description="Parent top-level comment ID when creating a reply. Replies to replies are not allowed.",
        examples=[12],
    )


class CommentRead(ORMModel):
    id: int = Field(description="Comment identifier.", examples=[101])
    content: str = Field(description="Comment body text.")
    article_id: int = Field(description="Article identifier this comment belongs to.", examples=[42])
    author_id: int = Field(description="Author identifier for the comment.", examples=[7])
    parent_id: Optional[int] = Field(default=None, description="Parent comment identifier for replies.")
    created_at: datetime = Field(description="Creation timestamp in UTC.")
    updated_at: datetime = Field(description="Last update timestamp in UTC.")
    author: Optional[UserRead] = Field(default=None, description="Expanded author details when available.")
    replies: list["CommentRead"] = Field(default_factory=list, description="Direct replies to this top-level comment.")


CommentRead.model_rebuild()
