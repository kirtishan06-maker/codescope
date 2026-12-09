"""Optional SQLAlchemy database connection and session management."""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from codescope_api.core.config import get_settings


def create_database_engine() -> Engine | None:
    """Create an engine only when DATABASE_URL is configured."""
    database_url = get_settings().database_url
    if not database_url:
        return None

    return create_engine(
        database_url,
        pool_pre_ping=True,
    )


engine = create_database_engine()

SessionLocal = (
    sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    if engine is not None
    else None
)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session when database configuration exists."""
    if SessionLocal is None:
        raise RuntimeError("Database is not configured. Set DATABASE_URL.")

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
