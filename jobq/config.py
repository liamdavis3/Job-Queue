"""Runtime configuration, read from environment variables only."""

import os


class ConfigError(RuntimeError):
    """Raised when a required environment variable is missing."""


def get_database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise ConfigError("DATABASE_URL is not set (see .env.example)")
    return url


def get_api_url() -> str:
    return os.environ.get("JOBQ_API_URL", "http://127.0.0.1:8000").rstrip("/")
