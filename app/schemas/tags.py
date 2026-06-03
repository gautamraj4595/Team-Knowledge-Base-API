from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class TagRead(ORMModel):
    id: int = Field(description="Tag identifier.", examples=[3])
    name: str = Field(description="Normalized tag name.", examples=["fastapi"])
    slug: str = Field(description="URL-safe tag slug.", examples=["fastapi"])


class TagWithCount(TagRead):
    article_count: int = Field(description="Number of published articles using this tag.", examples=[9])


class TagCreate(BaseModel):
    name: str = Field(description="New tag name.", examples=["platform"])


class TagArticleListItem(ORMModel):
    id: int = Field(description="Article identifier.", examples=[42])
    title: str = Field(description="Article title.", examples=["FastAPI Deployment Checklist"])
    slug: str = Field(description="Article slug.", examples=["fastapi-deployment-checklist"])
    summary: str | None = Field(default=None, description="Short article summary.")
    is_featured: bool = Field(description="Whether the article is featured.", examples=[False])
    view_count: int = Field(description="Number of recorded views.", examples=[128])
