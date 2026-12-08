"""Integration tests for PostgreSQL connectivity."""

import pytest

from energia_ar.config import DatabaseSettings
from energia_ar.database import check_connection, create_connection


@pytest.fixture
def database_settings() -> DatabaseSettings:
    """Load PostgreSQL settings from the environment."""
    return DatabaseSettings.from_env()


@pytest.mark.integration
def test_database_connection(
    database_settings: DatabaseSettings,
) -> None:
    """Verify that a real PostgreSQL connection can be established."""
    assert check_connection(database_settings) is True


@pytest.mark.integration
def test_database_identity(
    database_settings: DatabaseSettings,
) -> None:
    """Verify that the connection targets the expected database and user."""
    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute("SELECT current_database(), current_user")

        result = cursor.fetchone()

        assert result == (
            database_settings.database,
            database_settings.user,
        )


@pytest.mark.integration
def test_parameterized_query(
    database_settings: DatabaseSettings,
) -> None:
    """Verify that parameterized SQL queries execute correctly."""
    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            "SELECT %s::integer + %s::integer",
            (10, 20),
        )

        assert cursor.fetchone() == (30,)


@pytest.mark.integration
def test_connection_is_closed(
    database_settings: DatabaseSettings,
) -> None:
    """Verify that connections are released after use."""
    with create_connection(database_settings) as connection:
        assert not connection.closed

    assert connection.closed
