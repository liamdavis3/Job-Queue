"""Command-line entry point: python -m jobq.cli <command>."""

import argparse
import sys

from jobq.config import ConfigError
from jobq.db import apply_schema, create_pool


def init_db() -> None:
    pool = create_pool()
    try:
        apply_schema(pool)
    finally:
        pool.close()
    print("Schema applied.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jobq")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db", help="create tables from schema.sql")
    args = parser.parse_args(argv)

    try:
        if args.command == "init-db":
            init_db()
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
