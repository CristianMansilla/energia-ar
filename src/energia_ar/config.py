"""Application configuration management."""

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv


class ConfigurationError(Exception):
    """Raised when application configuration is invalid."""


def _required_env(name: str) -> str:
    """Return a required environment variable."""
    value = os.getenv(name)

    if value is None or not value.strip():
        raise ConfigurationError(f"Missing required environment variable: {name}")

    return value


@dataclass(frozen=True, slots=True)
class DatabaseSettings:
    """PostgreSQL connection settings."""

    host: str
    port: int
    database: str
    user: str
    password: str = field(repr=False)

    @classmethod
    def from_env(cls) -> "DatabaseSettings":
        """Load database settings from environment variables."""
        load_dotenv(override=False)

        raw_port = _required_env("POSTGRES_PORT")

        try:
            port = int(raw_port)
        except ValueError as exc:
            raise ConfigurationError("POSTGRES_PORT must be an integer") from exc

        if not 1 <= port <= 65535:
            raise ConfigurationError("POSTGRES_PORT must be between 1 and 65535")

        return cls(
            host=_required_env("POSTGRES_HOST"),
            port=port,
            database=_required_env("POSTGRES_DB"),
            user=_required_env("POSTGRES_USER"),
            password=_required_env("POSTGRES_PASSWORD"),
        )
