"""PostgreSQL connection pool and schema helpers."""

from pathlib import Path

from psycopg_pool import ConnectionPool

from jobq.config import get_database_url

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema.sql"


def create_pool(url: str | None = None) -> ConnectionPool:
    """Open a connection pool; falls back to DATABASE_URL."""
    dsn = url or get_database_url()
    pool = ConnectionPool(dsn, min_size=1, max_size=10, open=False)
    pool.open(wait=True, timeout=10)
    return pool


def apply_schema(pool: ConnectionPool) -> None:
    """Run schema.sql. Safe to repeat (CREATE TABLE IF NOT EXISTS)."""
    sql = SCHEMA_PATH.read_text()
    with pool.connection() as conn:
        conn.execute(sql)
