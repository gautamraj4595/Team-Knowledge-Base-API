from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from fastapi import Depends
from fastapi.encoders import jsonable_encoder
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.db.session import get_redis


class CacheService:
    def __init__(self, redis: Redis):
        self.redis = redis
        self.settings = get_settings()

    @staticmethod
    def list_key(params: Mapping[str, Any]) -> str:
        payload = json.dumps(sorted(params.items()), separators=(",", ":"), default=str)
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        return f"articles:list:{digest}"

    @staticmethod
    def detail_key(slug: str) -> str:
        return f"articles:detail:{slug}"

    @staticmethod
    def tags_key() -> str:
        return "tags:list"

    async def get_json(self, key: str) -> Any | None:
        if not self.settings.cache_enabled:
            return None
        try:
            payload = await self.redis.get(key)
        except RedisError:
            return None
        if payload is None:
            return None
        return json.loads(payload)

    async def set_json(self, key: str, value: Any, ttl_seconds: int) -> None:
        if not self.settings.cache_enabled:
            return None
        try:
            await self.redis.set(key, json.dumps(jsonable_encoder(value)), ex=ttl_seconds)
        except RedisError:
            return None

    async def delete(self, *keys: str) -> None:
        if not self.settings.cache_enabled:
            return None
        existing = [key for key in keys if key]
        if existing:
            try:
                await self.redis.delete(*existing)
            except RedisError:
                return

    async def invalidate_article_lists(self) -> None:
        if not self.settings.cache_enabled:
            return None
        try:
            cursor = 0
            while True:
                cursor, keys = await self.redis.scan(cursor=cursor, match="articles:list:*", count=200)
                if keys:
                    await self.redis.delete(*keys)
                if cursor == 0:
                    break
        except RedisError:
            return


async def get_cache_service(redis: Redis = Depends(get_redis)) -> CacheService:
    return CacheService(redis)
