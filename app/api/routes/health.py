from __future__ import annotations

from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session, get_redis

router = APIRouter()


async def perform_healthcheck(session: AsyncSession, redis: Redis) -> dict[str, str]:
    db_status = "ok"
    redis_status = "ok"

    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    try:
        await redis.ping()
    except Exception:
        redis_status = "error"

    overall = "ok" if db_status == "ok" and redis_status == "ok" else "degraded"
    return {"status": overall, "database": db_status, "redis": redis_status}


@router.get(
    "/health",
    summary="Check API dependencies",
    description="Checks database and Redis connectivity and returns an aggregate health status.",
    response_description="Overall health status for the API and its dependencies.",
)
async def healthcheck(
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
) -> dict[str, str]:
    return await perform_healthcheck(session, redis)
