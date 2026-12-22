"""Initialize PostgreSQL schema and contract views idempotently."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db import get_conn  # noqa: E402


def init_db() -> None:
    schema_sql = (ROOT / "sql" / "001_schema.sql").read_text(encoding="utf-8")
    views_sql = (ROOT / "sql" / "002_views.sql").read_text(encoding="utf-8")
    with get_conn() as conn:
        conn.execute(schema_sql)
        conn.execute(views_sql)
    print("Initialized schema (001_schema.sql) and contract views (002_views.sql).")


if __name__ == "__main__":
    init_db()
