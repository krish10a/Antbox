"""PostgreSQL connection pool helper using psycopg3 + psycopg_pool (Neon-ready)."""

from __future__ import annotations

import os
import threading
from contextlib import contextmanager
from typing import Iterator

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

load_dotenv()

DEFAULT_DATABASE_URL = "postgresql://antbox:antbox@localhost:5432/antbox"

_pool_lock = threading.Lock()
_pool: ConnectionPool | None = None
_pool_url: str | None = None


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)


def _get_pool() -> ConnectionPool:
    global _pool, _pool_url
    url = get_database_url()
    with _pool_lock:
        if _pool is None or _pool_url != url:
            if _pool is not None:
                _pool.close()
            is_serverless = os.getenv("VERCEL") == "1"
            _pool = ConnectionPool(
                conninfo=url,
                min_size=0 if is_serverless else 1,
                max_size=5 if is_serverless else 10,
                kwargs={"row_factory": dict_row},
                open=True,
            )
            _pool_url = url
        return _pool


@contextmanager
def get_conn(autocommit: bool = False) -> Iterator[psycopg.Connection]:
    pool = _get_pool()
    with pool.connection() as conn:
        prev_ac = conn.autocommit
        conn.autocommit = autocommit
        try:
            yield conn
            if not autocommit:
                conn.commit()
        except Exception:
            if not autocommit:
                conn.rollback()
            raise
        finally:
            conn.autocommit = prev_ac


def check_db_health() -> dict:
    with get_conn(autocommit=True) as conn:
        event_count = conn.execute("SELECT COUNT(*) AS cnt FROM raw_events").fetchone()["cnt"]
        dl_count = conn.execute("SELECT COUNT(*) AS cnt FROM dead_letter_events").fetchone()["cnt"]
        state_count = conn.execute("SELECT COUNT(*) AS cnt FROM candidate_state").fetchone()["cnt"]
    return {
        "db": "ok",
        "event_count": event_count,
        "dead_letter_count": dl_count,
        "candidate_state_count": state_count,
    }
