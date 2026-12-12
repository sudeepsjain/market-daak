"""
Shared test fixtures.

Sets dummy env BEFORE any app module imports (app.config validates settings at
import), and provides a fresh in-memory SQLite DB per test wired into the app's
engine module so get_session()/ensure_db() work unchanged.
"""

import os

os.environ.setdefault("TELEGRAM_BOT_TOKEN", "x")
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
os.environ.setdefault("GEMINI_API_KEY", "x")
os.environ.setdefault("RAZORPAY_KEY_ID", "x")
os.environ.setdefault("RAZORPAY_KEY_SECRET", "x")
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.db.engine as db_engine
from app.db.models import Base


@pytest_asyncio.fixture
async def db():
    """A fresh in-memory DB for one test, shared across connections via StaticPool."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Wire it into the app engine module so get_session()/ensure_db() use it.
    db_engine._engine = engine
    db_engine._session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        yield
    finally:
        await engine.dispose()
        db_engine._engine = None
        db_engine._session_factory = None
