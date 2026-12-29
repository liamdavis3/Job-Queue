from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


def test_create_job_returns_201_and_pending(client: TestClient) -> None:
    resp = client.post("/jobs", json={"name": "demo", "number": 42})
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "demo"
    assert body["number"] == 42
    assert body["status"] == "pending"
    assert set(body) == {"id", "name", "number", "status", "created_at"}


def test_create_job_strips_whitespace(client: TestClient) -> None:
    resp = client.post("/jobs", json={"name": "  demo  ", "number": 1})
    assert resp.json()["name"] == "demo"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": "x"},
        {"number": 1},
        {"name": "", "number": 1},
        {"name": "   ", "number": 1},
        {"name": "x" * 201, "number": 1},
        {"name": "x", "number": "abc"},
        {"name": "x", "number": 2**63},
        {"name": "x", "number": -(2**63) - 1},
        {"name": "x", "number": 1, "status": "done"},
    ],
)
def test_create_job_rejects_invalid_input(client: TestClient, payload: dict) -> None:
    assert client.post("/jobs", json=payload).status_code == 422


def test_create_job_accepts_bigint_bounds(client: TestClient) -> None:
    for number in (2**63 - 1, -(2**63)):
        resp = client.post("/jobs", json={"name": "edge", "number": number})
        assert resp.status_code == 201
        assert resp.json()["number"] == number


def test_get_job_round_trip(client: TestClient) -> None:
    created = client.post("/jobs", json={"name": "demo", "number": 7}).json()
    resp = client.get(f"/jobs/{created['id']}")
    assert resp.status_code == 200
    assert resp.json() == created


def test_get_unknown_job_returns_generic_404(client: TestClient) -> None:
    resp = client.get(f"/jobs/{uuid4()}")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Job not found"}


def test_get_job_with_malformed_id_returns_422(client: TestClient) -> None:
    assert client.get("/jobs/not-a-uuid").status_code == 422


def test_lifespan_creates_and_closes_its_own_pool(monkeypatch) -> None:
    import asyncio
    from types import SimpleNamespace

    from jobq import api

    closed = []
    fake_pool = SimpleNamespace(close=lambda: closed.append(True))
    monkeypatch.setattr(api, "create_pool", lambda: fake_pool)
    app = SimpleNamespace(state=SimpleNamespace())

    async def run() -> None:
        async with api.lifespan(app):
            assert app.state.pool is fake_pool

    asyncio.run(run())
    assert closed == [True]
