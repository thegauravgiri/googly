from __future__ import annotations

from collections.abc import AsyncGenerator
from pathlib import Path

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

import app.seed as seed_module
from app.database import build_engine, get_db, init_db
from app.main import app


@pytest_asyncio.fixture()
async def test_session_factory(tmp_path: Path):
    """Create an isolated temporary SQLite DB, run init_db + run_seed, yield session factory."""
    db_file = tmp_path / "test_googly.db"
    test_engine = build_engine(f"sqlite+aiosqlite:///{db_file}")

    await init_db(test_engine)

    factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    orig_session_local = seed_module.AsyncSessionLocal
    seed_module.AsyncSessionLocal = factory
    try:
        await seed_module.run_seed()
    finally:
        seed_module.AsyncSessionLocal = orig_session_local

    yield factory

    await test_engine.dispose()


@pytest_asyncio.fixture()
async def client(test_session_factory) -> AsyncGenerator[AsyncClient, None]:
    """Provide an AsyncClient wired via httpx.ASGITransport against the seeded test DB."""
    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture()
async def unseeded_session_factory(tmp_path: Path):
    """Create an empty temporary SQLite DB (tables created via init_db, no seeded users)."""
    db_file = tmp_path / "test_googly_empty.db"
    test_engine = build_engine(f"sqlite+aiosqlite:///{db_file}")

    await init_db(test_engine)

    factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    yield factory

    await test_engine.dispose()


@pytest_asyncio.fixture()
async def unseeded_client(unseeded_session_factory) -> AsyncGenerator[AsyncClient, None]:
    """Provide an AsyncClient against an empty DB for testing first-admin bootstrap."""
    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with unseeded_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()
