"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.config.settings import load_default_pricing
from src.db.database import DatabaseManager
from src.db.repository import Repository


@pytest.fixture
def temp_db(tmp_path: Path) -> Repository:
    db_file = tmp_path / "test_wa.db"
    db = DatabaseManager(f"sqlite:///{db_file}")
    db.init_db()
    return Repository(db)


@pytest.fixture
def pricing_config():
    return load_default_pricing()
