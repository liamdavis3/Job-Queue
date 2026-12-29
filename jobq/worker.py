"""Worker loop: claim a job, run a handler, record the outcome."""

import logging
import threading
from collections.abc import Callable

from psycopg_pool import ConnectionPool

from jobq.queue import claim_job, finish_job

logger = logging.getLogger("jobq.worker")

Handler = Callable[[dict], None]


def default_handler(job: dict) -> None:
    """Placeholder work. Replace with real processing for a given job."""
    logger.info("processing job %s", job["id"])


def run_once(pool: ConnectionPool, handler: Handler = default_handler) -> bool:
    """Claim and process one job. Returns False if the queue was empty."""
    job = claim_job(pool)
    if job is None:
        return False
    try:
        handler(job)
    except Exception:
        logger.exception("job %s failed", job["id"])
        finish_job(pool, job["id"], "failed")
    else:
        finish_job(pool, job["id"], "done")
    return True


def run_forever(
    pool: ConnectionPool,
    stop: threading.Event,
    handler: Handler = default_handler,
    poll_interval: float = 1.0,
) -> None:
    """Process jobs until `stop` is set. Sleeps only when the queue is empty."""
    while not stop.is_set():
        if not run_once(pool, handler):
            stop.wait(poll_interval)
