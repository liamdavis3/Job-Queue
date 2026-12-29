"""Command-line entry point: python -m jobq.cli <command>."""

import argparse
import json
import logging
import signal
import sys
import threading
from uuid import UUID

import httpx

from jobq.config import ConfigError, get_api_url
from jobq.db import apply_schema, create_pool
from jobq.worker import run_forever

TIMEOUT_SECONDS = 10.0


def init_db() -> None:
    pool = create_pool()
    try:
        apply_schema(pool)
    finally:
        pool.close()
    print("Schema applied.")


def worker(poll_interval: float) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    pool = create_pool()
    try:
        run_forever(pool, stop, poll_interval=poll_interval)
    finally:
        pool.close()


def _print_response(resp: httpx.Response) -> int:
    if resp.is_success:
        print(json.dumps(resp.json(), indent=2))
        return 0
    if resp.status_code == 404:
        print("error: job not found", file=sys.stderr)
    elif resp.status_code == 422:
        print("error: the server rejected the input", file=sys.stderr)
    else:
        print(f"error: server returned HTTP {resp.status_code}", file=sys.stderr)
    return 1


def submit(name: str, number: int) -> int:
    resp = httpx.post(
        f"{get_api_url()}/jobs",
        json={"name": name, "number": number},
        timeout=TIMEOUT_SECONDS,
    )
    return _print_response(resp)


def status(job_id: UUID) -> int:
    resp = httpx.get(f"{get_api_url()}/jobs/{job_id}", timeout=TIMEOUT_SECONDS)
    return _print_response(resp)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jobq")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="create tables from schema.sql")

    p_worker = sub.add_parser("worker", help="run a worker until interrupted")
    p_worker.add_argument("--poll-interval", type=float, default=1.0)

    p_submit = sub.add_parser("submit", help="submit a new job")
    p_submit.add_argument("name")
    p_submit.add_argument("number", type=int)

    p_status = sub.add_parser("status", help="show a job by id")
    p_status.add_argument("job_id", type=UUID)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "init-db":
            init_db()
            return 0
        if args.command == "worker":
            worker(args.poll_interval)
            return 0
        if args.command == "submit":
            return submit(args.name, args.number)
        return status(args.job_id)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except httpx.HTTPError:
        print("error: could not reach the API (is it running?)", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
