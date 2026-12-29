import os
import logging
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import declarative_base

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    logger.warning("DATABASE_URL is not set. Defaulting to local ./sqlite_dev.db")
    DATABASE_URL = "sqlite+aiosqlite:///./sqlite_dev.db"

engine = create_async_engine(
    DATABASE_URL,
    echo=True,
    pool_recycle=1800,
    # Neon closes connections when it goes idle. Check each one before reusing it.
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)

Base = declarative_base()


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
