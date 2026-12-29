from psycopg_pool import ConnectionPool

from jobq.queue import claim_job


def _insert(pool: ConnectionPool, name: str) -> None:
    with pool.connection() as conn:
        conn.execute("INSERT INTO jobs (name, number) VALUES (%s, 1)", (name,))


def test_claim_returns_none_when_queue_empty(pool: ConnectionPool) -> None:
    assert claim_job(pool) is None


def test_claim_marks_job_running_and_sets_claimed_at(pool: ConnectionPool) -> None:
    _insert(pool, "a")
    job = claim_job(pool)
    assert job is not None
    assert job["name"] == "a"
    assert job["status"] == "running"
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT claimed_at FROM jobs WHERE id = %s", (job["id"],)
        ).fetchone()
    assert row[0] is not None


def test_claim_takes_oldest_first(pool: ConnectionPool) -> None:
    for name in ("first", "second", "third"):
        _insert(pool, name)
    assert [claim_job(pool)["name"] for _ in range(3)] == ["first", "second", "third"]


def test_job_is_claimed_only_once(pool: ConnectionPool) -> None:
    _insert(pool, "only")
    assert claim_job(pool) is not None
    assert claim_job(pool) is None


def test_claim_skips_rows_locked_by_another_transaction(pool: ConnectionPool) -> None:
    _insert(pool, "locked")
    _insert(pool, "free")
    with pool.connection() as holder:
        holder.execute(
            "SELECT id FROM jobs WHERE name = 'locked' FOR UPDATE"
        )  # held until this block exits
        job = claim_job(pool)
    assert job is not None
    assert job["name"] == "free"
