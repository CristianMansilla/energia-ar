"""Load validated Georef province records into PostgreSQL."""

from collections.abc import Sequence
from typing import Any

from psycopg import Connection

from energia_ar.ingestion.georef.provinces import ProvinceRecord


def load_provinces(
    connection: Connection[Any],
    records: Sequence[ProvinceRecord],
) -> int:
    """Insert or update the canonical province catalog."""

    if not records:
        return 0

    query = """
        INSERT INTO core.provinces (
            province_code,
            province_name
        )
        VALUES (%s, %s)
        ON CONFLICT (province_code)
        DO UPDATE SET
            province_name = EXCLUDED.province_name
    """

    parameters = [
        (
            record.province_code,
            record.province_name,
        )
        for record in records
    ]

    with connection.cursor() as cursor:
        cursor.executemany(
            query,
            parameters,
        )

    return len(parameters)
