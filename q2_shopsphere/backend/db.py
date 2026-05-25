"""Shared database session helpers for tools and services."""

from contextlib import contextmanager

from sqlalchemy.orm import Session

from q2_shopsphere.backend.database import SessionLocal


@contextmanager
def get_session() -> Session:
    """Yield a SQLAlchemy session and close it when done."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
