"""Queue operations. Claiming is atomic: one job goes to exactly one worker."""

from uuid import UUID

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# The subquery locks the oldest pending row; SKIP LOCKED makes concurrent
# workers pass over rows another worker has locked instead of waiting on them
# or claiming the same one. The UPDATE runs in the same statement, so there is
# no gap between "find" and "claim".
CLAIM_SQL = """
UPDATE jobs
SET status = 'running', claimed_at = now()
WHERE id = (
    SELECT id FROM jobs
    WHERE status = 'pending'
    ORDER BY created_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
RETURNING id, name, number, status, created_at
"""


def claim_job(pool: ConnectionPool) -> dict | None:
    """Claim the oldest pending job, or return None if there is none."""
    with pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(CLAIM_SQL)
        return cur.fetchone()


def finish_job(pool: ConnectionPool, job_id: UUID, status: str) -> bool:
    """Mark a running job 'done' or 'failed'. Returns False if it wasn't running."""
    if status not in ("done", "failed"):
        raise ValueError("status must be 'done' or 'failed'")
    with pool.connection() as conn:
        cur = conn.execute(
            "UPDATE jobs SET status = %s, finished_at = now() "
            "WHERE id = %s AND status = 'running'",
            (status, job_id),
        )
        return cur.rowcount == 1
