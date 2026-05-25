import logging
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.models import Base

logger = logging.getLogger(__name__)

_engine = None
_session_factory: async_sessionmaker | None = None


def init_db(database_url: str) -> None:
    global _engine, _session_factory
    # Railway provides postgresql:// — SQLAlchemy async needs postgresql+asyncpg://
    if database_url.startswith("postgresql://"):
        database_url = database_url.replace("postgresql://", "postgresql+asyncpg://", 1)
    _engine = create_async_engine(database_url, echo=False)
    _session_factory = async_sessionmaker(_engine, expire_on_commit=False)
    logger.info("Database engine initialised: %s", database_url.split("://")[0])


async def create_tables() -> None:
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created/verified.")


@asynccontextmanager
async def get_session() -> AsyncSession:
    """Async context manager that yields a database session."""
    async with _session_factory() as session:
        yield session
