import threading

from psycopg_pool import ConnectionPool

from jobq import cli
from jobq.queue import claim_job, finish_job
from jobq.worker import run_forever, run_once


def _insert(pool: ConnectionPool, name: str = "j") -> None:
    with pool.connection() as conn:
        conn.execute("INSERT INTO jobs (name, number) VALUES (%s, 1)", (name,))


def _row(pool: ConnectionPool, name: str) -> tuple:
    with pool.connection() as conn:
        return conn.execute(
            "SELECT status, finished_at FROM jobs WHERE name = %s", (name,)
        ).fetchone()


def test_run_once_on_empty_queue_returns_false(pool: ConnectionPool) -> None:
    assert run_once(pool) is False


def test_run_once_marks_job_done(pool: ConnectionPool) -> None:
    _insert(pool, "ok")
    assert run_once(pool) is True
    status, finished_at = _row(pool, "ok")
    assert status == "done"
    assert finished_at is not None


def test_failing_handler_marks_job_failed(pool: ConnectionPool) -> None:
    _insert(pool, "bad")

    def boom(job: dict) -> None:
        raise RuntimeError("nope")

    assert run_once(pool, boom) is True
    status, finished_at = _row(pool, "bad")
    assert status == "failed"
    assert finished_at is not None


def test_run_forever_drains_queue_then_stops(pool: ConnectionPool) -> None:
    for name in ("a", "b", "c"):
        _insert(pool, name)
    stop = threading.Event()
    seen: list[str] = []

    def handler(job: dict) -> None:
        seen.append(job["name"])
        if len(seen) == 3:
            stop.set()

    run_forever(pool, stop, handler, poll_interval=0.01)
    assert seen == ["a", "b", "c"]


def test_run_forever_returns_immediately_if_already_stopped(
    pool: ConnectionPool,
) -> None:
    _insert(pool, "untouched")
    stop = threading.Event()
    stop.set()
    run_forever(pool, stop)
    assert _row(pool, "untouched")[0] == "pending"


def test_finish_job_only_affects_running_jobs(pool: ConnectionPool) -> None:
    _insert(pool, "p")
    job = claim_job(pool)
    assert finish_job(pool, job["id"], "done") is True
    assert finish_job(pool, job["id"], "failed") is False
    assert _row(pool, "p")[0] == "done"


def test_finish_job_rejects_bad_status(pool: ConnectionPool) -> None:
    import pytest

    with pytest.raises(ValueError):
        finish_job(pool, "00000000-0000-0000-0000-000000000000", "pending")


def test_cli_worker_runs_and_closes_pool(monkeypatch) -> None:
    calls = {}

    class FakePool:
        def close(self) -> None:
            calls["closed"] = True

    monkeypatch.setattr(cli, "create_pool", lambda: FakePool())
    monkeypatch.setattr(
        cli,
        "run_forever",
        lambda pool, stop, poll_interval: calls.update(interval=poll_interval),
    )
    assert cli.main(["worker", "--poll-interval", "0.5"]) == 0
    assert calls == {"interval": 0.5, "closed": True}


def test_run_forever_waits_when_queue_is_empty(pool: ConnectionPool) -> None:
    stop = threading.Event()
    timer = threading.Timer(0.1, stop.set)
    timer.start()
    run_forever(pool, stop, poll_interval=0.01)
    timer.join()
    assert stop.is_set()
