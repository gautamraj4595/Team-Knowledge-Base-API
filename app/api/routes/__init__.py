from fastapi import APIRouter

from app.api.routes.admin import router as admin_router
from app.api.routes.articles import router as articles_router
from app.api.routes.comments import router as comments_router
from app.api.routes.auth import router as auth_router
from app.api.routes.bookmarks import router as bookmarks_router
from app.api.routes.health import router as health_router
from app.api.routes.tags import router as tags_router

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(articles_router, prefix="/articles", tags=["articles"])
api_router.include_router(comments_router, prefix="/comments", tags=["comments"])
api_router.include_router(tags_router, prefix="/tags", tags=["tags"])
api_router.include_router(bookmarks_router, prefix="/bookmarks", tags=["bookmarks"])
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(health_router, tags=["health"])
