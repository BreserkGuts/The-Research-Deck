"""Shared Pytest fixtures with isolated SQLite test databases."""

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_engine, reset_engine_cache
from app.main import create_app


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[Path, None, None]:
    db_file = tmp_path / "test_research_desk.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("RESEARCH_PROVIDER_MODE", "mock")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("MARKET_DATA_API_KEY", "")
    monkeypatch.setenv("NEWS_API_KEY", "")
    monkeypatch.setenv("MACRO_DATA_API_KEY", "")

    get_settings.cache_clear()
    reset_engine_cache()
    Base.metadata.create_all(bind=get_engine())
    yield db_file
    reset_engine_cache()
    get_settings.cache_clear()


@pytest.fixture()
def client(isolated_env: Path) -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
