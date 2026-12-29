"""FastAPI application: submit a job and look it up."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from jobq.db import create_pool
from jobq.models import JobCreate, JobOut


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    pool = getattr(app.state, "pool", None)
    owns_pool = pool is None
    if owns_pool:
        app.state.pool = create_pool()
    try:
        yield
    finally:
        if owns_pool:
            app.state.pool.close()


app = FastAPI(title="jobq", lifespan=lifespan)


def get_pool(request: Request) -> ConnectionPool:
    return request.app.state.pool


Pool = Annotated[ConnectionPool, Depends(get_pool)]


@app.post("/jobs", response_model=JobOut, status_code=201)
def create_job(body: JobCreate, pool: Pool) -> dict:
    with pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "INSERT INTO jobs (name, number) VALUES (%s, %s) "
            "RETURNING id, name, number, status, created_at",
            (body.name, body.number),
        )
        return cur.fetchone()


@app.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: UUID, pool: Pool) -> dict:
    with pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "SELECT id, name, number, status, created_at FROM jobs WHERE id = %s",
            (job_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return row
