import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from jobq.api import app
from jobq.db import apply_schema, create_pool


@pytest.fixture(scope="session")
def pool() -> Iterator[ConnectionPool]:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    if url == os.environ.get("DATABASE_URL"):
        pytest.fail("TEST_DATABASE_URL must differ from DATABASE_URL")
    test_pool = create_pool(url)
    apply_schema(test_pool)
    yield test_pool
    test_pool.close()


@pytest.fixture(autouse=True)
def clean_jobs(pool: ConnectionPool) -> None:
    with pool.connection() as conn:
        conn.execute("TRUNCATE jobs")


@pytest.fixture
def client(pool: ConnectionPool) -> Iterator[TestClient]:
    app.state.pool = pool
    with TestClient(app) as test_client:
        yield test_client
