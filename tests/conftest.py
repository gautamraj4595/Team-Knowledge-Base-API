from __future__ import annotations

import asyncio
import os
import tempfile
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

PYTEST_RUNTIME_TEMP = Path(tempfile.gettempdir()) / f"team-kb-pytest-{os.getpid()}"
PYTEST_RUNTIME_TEMP.mkdir(parents=True, exist_ok=True)
os.environ["TEMP"] = str(PYTEST_RUNTIME_TEMP)
os.environ["TMP"] = str(PYTEST_RUNTIME_TEMP)
os.environ["TMPDIR"] = str(PYTEST_RUNTIME_TEMP)
tempfile.tempdir = str(PYTEST_RUNTIME_TEMP)

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_suite.db"
os.environ["SYNC_DATABASE_URL"] = "sqlite:///./test_suite.db"
os.environ["REDIS_URL"] = "redis://localhost:6379/15"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-suite-1234567890"

from app.db.base import Base
from app.db.session import get_db_session, get_redis
from app.main import app
from app.api.routes import articles as articles_routes
from app.models.knowledge import User, UserRole
from app.services.auth import create_access_token, hash_password
from app.services.cache import CacheService, get_cache_service


class FakeRedis:
    def __init__(self) -> None:
        self._store: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self._store.get(key)

    async def ping(self) -> bool:
        return True

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self._store[key] = value

    async def delete(self, *keys: str) -> int:
        deleted = 0
        for key in keys:
            deleted += key in self._store
            self._store.pop(key, None)
        return deleted

    async def scan(self, cursor: int = 0, match: str | None = None, count: int = 200) -> tuple[int, list[str]]:
        if not match or match == "*":
            keys = list(self._store)
        elif match.endswith("*"):
            prefix = match[:-1]
            keys = [key for key in self._store if key.startswith(prefix)]
        else:
            keys = [key for key in self._store if key == match]
        return 0, keys[:count]


@pytest.fixture
def run_async():
    def _run(awaitable):
        return asyncio.run(awaitable)

    return _run


@pytest.fixture
def db_session_factory(tmp_path) -> Iterator[async_sessionmaker[AsyncSession]]:
    db_path = tmp_path / "test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", future=True)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async def _prepare() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def _dispose() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await engine.dispose()

    asyncio.run(_prepare())
    try:
        yield factory
    finally:
        asyncio.run(_dispose())


@pytest.fixture
def fake_cache() -> CacheService:
    return CacheService(FakeRedis())


def reset_rate_limits() -> None:
    limiter = getattr(app.state, "limiter", None)
    storage = getattr(limiter, "_storage", None)
    reset = getattr(storage, "reset", None)
    if callable(reset):
        reset()


@pytest.fixture
def test_app(db_session_factory: async_sessionmaker[AsyncSession], fake_cache: CacheService):
    original_session_local = articles_routes.SessionLocal

    async def override_get_db_session() -> AsyncIterator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    async def override_get_cache_service() -> CacheService:
        return fake_cache

    async def override_get_redis() -> AsyncIterator[FakeRedis]:
        yield fake_cache.redis

    reset_rate_limits()
    app.dependency_overrides[get_db_session] = override_get_db_session
    app.dependency_overrides[get_cache_service] = override_get_cache_service
    app.dependency_overrides[get_redis] = override_get_redis
    articles_routes.SessionLocal = db_session_factory
    try:
        yield app
    finally:
        reset_rate_limits()
        articles_routes.SessionLocal = original_session_local
        app.dependency_overrides.clear()


@pytest.fixture
def client(test_app):
    async def _make_client() -> AsyncClient:
        transport = ASGITransport(app=test_app)
        return AsyncClient(transport=transport, base_url="http://testserver")

    return _make_client


@pytest.fixture
def seed_user(db_session_factory: async_sessionmaker[AsyncSession], run_async):
    def _seed(
        *,
        email: str = "author@example.com",
        display_name: str = "Author",
        role: UserRole = UserRole.MEMBER,
    ) -> User:
        async def _create() -> User:
            async with db_session_factory() as session:
                user = User(
                    email=email,
                    password_hash=hash_password("password123"),
                    display_name=display_name,
                    role=role,
                )
                session.add(user)
                await session.commit()
                await session.refresh(user)
                return user

        return run_async(_create())

    return _seed


@pytest.fixture
def auth_headers():
    def _headers(user: User) -> dict[str, str]:
        return {"Authorization": f"Bearer {create_access_token(user)}"}

    return _headers
