"""SQLAlchemy engine/session setup and schema initialisation."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import resolve_db_url


class Base(DeclarativeBase):
    """Declarative base for every ORM model (models.py)."""


def make_engine(db_url: str | None = None):
    url = resolve_db_url(db_url)
    kwargs: dict = {}
    if url.startswith("sqlite"):
        # FastAPI may touch the DB from different threads.
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(url, **kwargs)


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    """Create all tables (idempotent). Used on startup and in tests."""
    from app import models  # noqa: F401  (import registers the mappings)

    Base.metadata.create_all(bind=engine)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a scoped session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Context-managed session for scripts (seed, reminders CLI)."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
