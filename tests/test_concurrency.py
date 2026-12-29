"""Many workers hammering one queue: every job must be handled exactly once."""

import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from psycopg_pool import ConnectionPool

from jobq.queue import claim_job
from jobq.worker import run_once

JOBS = 200
WORKERS = 8


def _seed(pool: ConnectionPool, count: int) -> None:
    with pool.connection() as conn:
        conn.execute(
            "INSERT INTO jobs (name, number) SELECT 'j' || g, g FROM "
            "generate_series(1, %s) AS g",
            (count,),
        )


def _drain_claims(pool: ConnectionPool) -> list:
    claimed = []
    while (job := claim_job(pool)) is not None:
        claimed.append(job["id"])
    return claimed


def test_concurrent_claims_never_duplicate(pool: ConnectionPool) -> None:
    _seed(pool, JOBS)
    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        results = list(executor.map(lambda _: _drain_claims(pool), range(WORKERS)))
    all_ids = [job_id for worker_ids in results for job_id in worker_ids]
    assert len(all_ids) == JOBS
    assert len(set(all_ids)) == JOBS


def test_concurrent_workers_handle_each_job_once(pool: ConnectionPool) -> None:
    _seed(pool, JOBS)
    handled: Counter = Counter()
    lock = threading.Lock()

    def handler(job: dict) -> None:
        with lock:
            handled[job["id"]] += 1

    def work(_: int) -> None:
        while run_once(pool, handler):
            pass

    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        list(executor.map(work, range(WORKERS)))

    assert len(handled) == JOBS
    assert set(handled.values()) == {1}
    with pool.connection() as conn:
        rows = conn.execute("SELECT status, count(*) FROM jobs GROUP BY 1").fetchall()
    assert rows == [("done", JOBS)]
