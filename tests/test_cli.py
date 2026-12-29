import httpx
import pytest

from jobq import cli
from jobq.config import ConfigError, get_api_url, get_database_url

JOB = {
    "id": "6f1c1d0e-9a43-4b57-8a32-0f0a5b1c2d3e",
    "name": "demo",
    "number": 42,
    "status": "pending",
    "created_at": "2026-01-01T00:00:00Z",
}


def test_submit_prints_job(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        cli.httpx, "post", lambda *a, **k: httpx.Response(201, json=JOB)
    )
    assert cli.main(["submit", "demo", "42"]) == 0
    assert JOB["id"] in capsys.readouterr().out


def test_status_prints_job(monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli.httpx, "get", lambda *a, **k: httpx.Response(200, json=JOB))
    assert cli.main(["status", JOB["id"]]) == 0
    assert '"demo"' in capsys.readouterr().out


@pytest.mark.parametrize(
    ("code", "message"),
    [(404, "not found"), (422, "rejected"), (500, "HTTP 500")],
)
def test_error_statuses_exit_1(monkeypatch, capsys, code, message) -> None:
    monkeypatch.setattr(cli.httpx, "get", lambda *a, **k: httpx.Response(code))
    assert cli.main(["status", JOB["id"]]) == 1
    assert message in capsys.readouterr().err


def test_unreachable_api_exits_2(monkeypatch, capsys) -> None:
    def boom(*args, **kwargs):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(cli.httpx, "get", boom)
    assert cli.main(["status", JOB["id"]]) == 2
    assert "could not reach" in capsys.readouterr().err


def test_status_rejects_malformed_uuid() -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["status", "nope"])
    assert exc.value.code == 2


def test_init_db_applies_schema(pool, monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli, "create_pool", lambda: pool)
    monkeypatch.setattr(pool, "close", lambda: None)
    assert cli.main(["init-db"]) == 0
    assert "Schema applied" in capsys.readouterr().out


def test_missing_database_url_exits_2(monkeypatch, capsys) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert cli.main(["init-db"]) == 2
    assert "DATABASE_URL" in capsys.readouterr().err


def test_config_helpers(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ConfigError):
        get_database_url()
    monkeypatch.setenv("JOBQ_API_URL", "http://example.test:9000/")
    assert get_api_url() == "http://example.test:9000"
    monkeypatch.delenv("JOBQ_API_URL")
    assert get_api_url() == "http://127.0.0.1:8000"


def test_get_database_url_returns_value(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://example.test/db")
    assert get_database_url() == "postgresql://example.test/db"
