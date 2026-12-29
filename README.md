# jobq

A distributed job queue built with Python, FastAPI, and PostgreSQL.

Clients submit jobs over HTTP. Any number of workers pull jobs from a shared
PostgreSQL table. Each job is handed to exactly one worker, even when many
workers poll at the same time.

## How it works

- **Submit:** `POST /jobs` stores a job with status `pending`.
- **Claim:** a worker runs one SQL statement that locks the oldest pending row
  with `FOR UPDATE SKIP LOCKED` and sets it to `running`. Finding and claiming
  happen in the same statement, so two workers can never get the same job, and
  workers skip rows others have locked instead of waiting on them.
- **Finish:** the worker runs a handler, then marks the job `done` or `failed`
  and records `finished_at`. A job can only be finished while it is `running`.

Statuses: `pending` -> `running` -> `done` | `failed`.

## Requirements

- Python 3.13
- Docker (for PostgreSQL 17)

## Setup

```bash
cp .env.example .env
```

Edit `.env` and set one strong password (letters and digits) in all three of
`POSTGRES_PASSWORD`, `DATABASE_URL` and `TEST_DATABASE_URL`. Keep the user
`jobq` and port `5433`. `.env` is gitignored; never commit it.

```bash
docker compose up -d            # wait until `docker compose ps` shows healthy

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

set -a; source .env; set +a     # load variables into this shell
python -m jobq.cli init-db      # creates the tables
```

Run the last two lines in every new terminal (`source .venv/bin/activate` and
`set -a; source .env; set +a`).

If you change the database password after the first `docker compose up`, run
`docker compose down -v` first. This deletes the local data.

## Usage

Start the API:

```bash
uvicorn jobq.api:app --port 8000
```

Start one or more workers (separate terminals; Ctrl+C finishes the current job
and exits):

```bash
python -m jobq.cli worker [--poll-interval 1.0]
```

Submit and inspect jobs:

```bash
python -m jobq.cli submit demo 42
python -m jobq.cli status <job-id>
```

Or over HTTP:

```bash
curl -s -X POST localhost:8000/jobs \
  -H 'content-type: application/json' \
  -d '{"name":"demo","number":42}'
curl -s localhost:8000/jobs/<job-id>
```

| Endpoint | Description |
|----------|-------------|
| `POST /jobs` | Body `{"name": str (1-200 chars), "number": int (64-bit)}`. Returns `201` and the job. Unknown fields are rejected. |
| `GET /jobs/{id}` | Returns the job, or `404`. A malformed id returns `422`. |

The CLI reads `JOBQ_API_URL` (default `http://127.0.0.1:8000`).

The default worker handler only logs the job id. To do real work, pass your own
handler to `jobq.worker.run_forever`.

## Development

```bash
pytest --cov=jobq     # fails below 90% coverage
ruff check .
ruff format --check .
pip-audit
```

Tests use the separate `jobq_test` database (`TEST_DATABASE_URL`) and truncate
its `jobs` table between tests. The suite refuses to run if `TEST_DATABASE_URL`
equals `DATABASE_URL`.

## Known limitations (v0.1.0)

- **Stuck jobs:** if a worker is killed hard (SIGKILL, crash, power loss) while
  running a job, that job stays `running` forever. There is no timeout or
  reaper yet.
- **No retries:** a failed job stays `failed`.
- **No authentication or rate limiting:** the API is meant for localhost. Add
  both before exposing it on a network.
- **Single tenant:** there is no per-user isolation, so no row level security.
- **Local-only database:** Docker binds Postgres to `127.0.0.1` only.
