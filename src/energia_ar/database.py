"""PostgreSQL database connectivity."""

import psycopg
from psycopg.rows import TupleRow, tuple_row

from energia_ar.config import DatabaseSettings


def create_connection(
    settings: DatabaseSettings,
) -> psycopg.Connection[TupleRow]:
    """Create a PostgreSQL database connection."""
    return psycopg.connect(
        host=settings.host,
        port=settings.port,
        dbname=settings.database,
        user=settings.user,
        password=settings.password,
        connect_timeout=10,
        application_name="energia-ar",
        row_factory=tuple_row,
    )


def check_connection(settings: DatabaseSettings) -> bool:
    """Check whether PostgreSQL is reachable."""
    with (
        create_connection(settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute("SELECT 1")
        return cursor.fetchone() == (1,)
