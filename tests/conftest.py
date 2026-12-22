"""Pytest fixtures using an isolated PostgreSQL 16 test database (antbox_test)."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import psycopg
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _derive_test_db_url(base_url: str) -> str:
    parsed = urlparse(base_url)
    return urlunparse(parsed._replace(path="/antbox_test"))


@pytest.fixture(scope="session")
def test_db_url() -> str:
    base_url = os.getenv("DATABASE_URL", "postgresql://antbox:antbox@localhost:5432/antbox")
    t_url = os.getenv("TEST_DATABASE_URL", _derive_test_db_url(base_url))

    # Create antbox_test if it does not already exist
    with psycopg.connect(base_url, autocommit=True) as admin_conn:
        exists = admin_conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = 'antbox_test'"
        ).fetchone()
        if not exists:
            admin_conn.execute("CREATE DATABASE antbox_test")

    os.environ["DATABASE_URL"] = t_url
    # Reset cached pool so it connects to antbox_test
    import app.db as app_db
    if app_db._pool is not None:
        app_db._pool.close()
        app_db._pool = None

    schema_sql = (ROOT / "sql" / "001_schema.sql").read_text(encoding="utf-8")
    views_sql = (ROOT / "sql" / "002_views.sql").read_text(encoding="utf-8")
    with psycopg.connect(t_url, autocommit=True) as conn:
        conn.execute(schema_sql)
        conn.execute(views_sql)

    return t_url


@pytest.fixture(autouse=True)
def clean_tables(test_db_url: str):
    with psycopg.connect(test_db_url, autocommit=True) as conn:
        conn.execute(
            """
            TRUNCATE raw_events, dead_letter_events, candidate_state,
                     requirements, deployments_snapshot, messages, agent_traces
            RESTART IDENTITY
            """
        )
    yield


@pytest.fixture()
def client(test_db_url: str) -> TestClient:
    from app.main import app
    return TestClient(app)
