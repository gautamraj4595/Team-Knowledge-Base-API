from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.routes import api_router
from app.api.routes.health import perform_healthcheck
from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.db.session import SessionLocal, redis_client

settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Internal team knowledge base API for authentication, article publishing, threaded comments, "
        "bookmarks, tags, and admin moderation workflows."
    ),
    summary="Knowledge base backend for internal content and collaboration workflows.",
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get(
    "/health",
    tags=["health"],
    summary="Check service health",
    description="Runs lightweight connectivity checks against PostgreSQL and Redis.",
    response_description="Overall health status for the API and its backing services.",
)
async def healthcheck() -> dict[str, str]:
    async with SessionLocal() as session:
        return await perform_healthcheck(session, redis_client)
