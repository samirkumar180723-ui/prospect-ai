"""Test configuration: isolated SQLite DB + deterministic mock LLM.

Environment is set BEFORE any ``app`` import so the module-level engine
binds to the throwaway test database.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

TEST_DB = Path(tempfile.mkdtemp(prefix="prospectai_test_")) / "test.db"
os.environ["DB_URL"] = f"sqlite:///{TEST_DB}"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["API_TOKEN"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def db():
    """Fresh schema per test (drop & recreate on the shared test engine)."""
    Base.metadata.drop_all(bind=engine)
    init_db()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db):
    with TestClient(app) as test_client:
        yield test_client
