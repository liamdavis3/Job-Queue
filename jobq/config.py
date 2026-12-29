"""Runtime configuration, read from environment variables only."""

import os


class ConfigError(RuntimeError):
    """Raised when a required environment variable is missing."""


def get_database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise ConfigError("DATABASE_URL is not set (see .env.example)")
    return url
