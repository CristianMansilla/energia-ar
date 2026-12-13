"""Resolve CAMMESA geographic names using canonical Georef codes."""

from typing import Final

import psycopg
from psycopg.rows import TupleRow

CAMMESA_SOURCE_CODE: Final[str] = "CAMMESA"

CAMMESA_PROVINCE_ALIASES: Final[tuple[tuple[str, str], ...]] = (
    ("BUENOS AIRES", "06"),
    ("CATAMARCA", "10"),
    ("CHACO", "22"),
    ("CHUBUT", "26"),
    ("CORDOBA", "14"),
    ("CORRIENTES", "18"),
    ("ENTRE RIOS", "30"),
    ("FORMOSA", "34"),
    ("JUJUY", "38"),
    ("LA PAMPA", "42"),
    ("LA RIOJA", "46"),
    ("MENDOZA", "50"),
    ("MISIONES", "54"),
    ("NEUQUEN", "58"),
    ("RIO NEGRO", "62"),
    ("SALTA", "66"),
    ("SAN JUAN", "70"),
    ("SAN LUIS", "74"),
    ("SANTA CRUZ", "78"),
    ("SANTA FE", "82"),
    ("SGO.DEL ESTERO", "86"),
    ("TUCUMAN", "90"),
)


def load_cammesa_province_aliases(
    connection: psycopg.Connection[TupleRow],
) -> int:
    """Register CAMMESA province mappings without creating duplicates."""

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT source_id
            FROM metadata.data_sources
            WHERE source_code = %s
            """,
            (CAMMESA_SOURCE_CODE,),
        )

        source = cursor.fetchone()

        if source is None:
            raise ValueError("CAMMESA source is not registered.")

        source_id = int(source[0])

        cursor.execute(
            """
            SELECT province_code
            FROM core.provinces
            """
        )

        available_codes = {str(row[0]) for row in cursor.fetchall()}

        required_codes = {province_code for _, province_code in CAMMESA_PROVINCE_ALIASES}

        missing_codes = required_codes - available_codes

        if missing_codes:
            raise ValueError(
                "Missing canonical province codes: " + ", ".join(sorted(missing_codes))
            )

        cursor.executemany(
            """
            INSERT INTO core.province_aliases (
                source_id,
                source_province_name,
                province_code
            )
            VALUES (%s, %s, %s)
            ON CONFLICT (source_id, source_province_name)
            DO UPDATE SET
                province_code = EXCLUDED.province_code
            WHERE core.province_aliases.province_code
                IS DISTINCT FROM EXCLUDED.province_code
            """,
            [
                (source_id, source_name, province_code)
                for source_name, province_code in CAMMESA_PROVINCE_ALIASES
            ],
        )

        return cursor.rowcount
