"""Database connection management.

Provides engine creation, session factory, and table creation helpers.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.config.settings import settings
from src.utils.logger import logger

DATABASE_URL = (
    f"postgresql+psycopg://"
    f"{settings.DB_USER}:"
    f"{settings.DB_PASSWORD}@"
    f"{settings.DB_HOST}:"
    f"{settings.DB_PORT}/"
    f"{settings.DB_NAME}"
)


def create_db_engine():
    """Create a SQLAlchemy engine from environment settings."""
    try:
        engine = create_engine(
            DATABASE_URL,
            echo=settings.DB_ECHO,
            pool_size=5,
            max_overflow=10,
            pool_pre_ping=True,
        )
        logger.info(f"Database engine created: {settings.DB_HOST}:{settings.DB_PORT}/{settings.DB_NAME}")
        return engine
    except Exception as exc:
        logger.error(f"Database Connection Failed: {exc}")
        raise


def create_session_factory(engine):
    """Create a session factory bound to the engine."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def create_tables(engine):
    """Create all tables defined by the ORM models."""
    from src.database.base import Base
    from src.database import models  # noqa: F401 — registers models

    Base.metadata.create_all(engine)
    logger.info("All tables created (if not already existing)")


engine = None
SessionFactory = None


def init_db():
    """Initialize engine and session factory (idempotent)."""
    global engine, SessionFactory
    if engine is None:
        engine = create_db_engine()
        SessionFactory = create_session_factory(engine)
    return engine, SessionFactory
