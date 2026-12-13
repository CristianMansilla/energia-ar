"""Integration tests for the analytics star schema load and reconciliation."""

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from typing import Final
from uuid import uuid4

import psycopg
import pytest
from psycopg.rows import TupleRow

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection

pytestmark = pytest.mark.integration

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]
LOAD_SQL_PATH: Final[Path] = REPO_ROOT / "sql" / "analytics" / "load_star_schema.sql"
VALIDATE_SQL_PATH: Final[Path] = REPO_ROOT / "sql" / "analytics" / "validate_analytics.sql"

TEST_DATE_SUMMER: Final[date] = date(2099, 1, 15)  # Thursday, Verano
TEST_DATE_WINTER: Final[date] = date(2099, 7, 18)  # Saturday, Invierno (weekend)
TEST_PROVINCE_CODE: Final[str] = "TANA"
TEST_PROVINCE_NAME: Final[str] = "Test Analytics Province"
TEST_CAMMESA_ALIAS: Final[str] = "TEST ANALYTICS"


@pytest.fixture
def connection() -> Iterator[psycopg.Connection[TupleRow]]:
    """Provide an isolated database connection rolled back after each test."""
    database_connection = create_connection(DatabaseSettings.from_env())
    try:
        yield database_connection
    finally:
        database_connection.rollback()
        database_connection.close()


def _seed_core_sample(connection: psycopg.Connection[TupleRow]) -> int:
    """Insert minimal core records for analytics load and reconciliation tests."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT source_id
            FROM metadata.data_sources
            WHERE source_code = 'CAMMESA'
            """
        )
        source_row = cursor.fetchone()
        assert source_row is not None
        source_id = int(source_row[0])

        file_hash = sha256(uuid4().bytes).hexdigest()
        cursor.execute(
            """
            INSERT INTO metadata.source_files (
                source_id, file_name, file_path, sha256, size_bytes
            )
            VALUES (%s, %s, %s, %s, %s)
            RETURNING file_id
            """,
            (source_id, f"test_{uuid4().hex}.xlsx", "test/sample.xlsx", file_hash, 128),
        )
        file_row = cursor.fetchone()
        assert file_row is not None
        file_id = int(file_row[0])

        now = datetime(2099, 1, 20, tzinfo=UTC)
        cursor.execute(
            """
            INSERT INTO metadata.ingestion_runs (
                file_id, pipeline_name, status, started_at, finished_at,
                rows_read, rows_loaded, rows_rejected
            )
            VALUES (%s, 'cammesa_hourly_demand', 'SUCCESS', %s, %s, 2, 2, 0)
            RETURNING run_id
            """,
            (file_id, now, now),
        )
        run_row = cursor.fetchone()
        assert run_row is not None
        run_id = int(run_row[0])

        cursor.execute(
            """
            INSERT INTO core.provinces (province_code, province_name)
            VALUES (%s, %s)
            RETURNING province_id
            """,
            (TEST_PROVINCE_CODE, TEST_PROVINCE_NAME),
        )
        province_row = cursor.fetchone()
        assert province_row is not None
        province_id = int(province_row[0])

        cursor.execute(
            """
            INSERT INTO core.province_aliases (source_id, source_province_name, province_code)
            VALUES (%s, %s, %s)
            """,
            (source_id, TEST_CAMMESA_ALIAS, TEST_PROVINCE_CODE),
        )

        sample_rows = [
            (1, TEST_DATE_SUMMER, 14, Decimal("125.50")),
            (2, TEST_DATE_WINTER, 21, Decimal("200.25")),
        ]
        for row_num, rep_date, rep_hour, demand in sample_rows:
            cursor.execute(
                """
                INSERT INTO staging.hourly_demand (
                    run_id, source_row_number, reporting_date, reporting_hour,
                    province_name, demand_mwh
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING staging_id
                """,
                (run_id, row_num, rep_date, rep_hour, TEST_CAMMESA_ALIAS, demand),
            )
            staging_row = cursor.fetchone()
            assert staging_row is not None
            staging_id = int(staging_row[0])

            cursor.execute(
                """
                INSERT INTO core.hourly_demand (
                    province_id, reporting_date, reporting_hour, demand_mwh, staging_id
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (province_id, rep_date, rep_hour, demand, staging_id),
            )

    return province_id


def test_load_and_validate_star_schema_is_idempotent(
    connection: psycopg.Connection[TupleRow],
) -> None:
    """Loading twice produces identical dimensions, facts, and passes validation."""
    province_id = _seed_core_sample(connection)
    load_sql = LOAD_SQL_PATH.read_text(encoding="utf-8")
    validate_sql = VALIDATE_SQL_PATH.read_text(encoding="utf-8")

    with connection.cursor() as cursor:
        cursor.execute(load_sql)
        cursor.execute(load_sql)
        cursor.execute(validate_sql)

        cursor.execute("SELECT COUNT(*) FROM analytics.dim_hour")
        hour_count = cursor.fetchone()
        assert hour_count == (24,)

        cursor.execute(
            """
            SELECT province_code, province_name, cammesa_name
            FROM analytics.dim_province
            WHERE province_key = %s
            """,
            (province_id,),
        )
        assert cursor.fetchone() == (
            TEST_PROVINCE_CODE,
            TEST_PROVINCE_NAME,
            TEST_CAMMESA_ALIAS,
        )

        cursor.execute(
            """
            SELECT date_key, season, is_weekend
            FROM analytics.dim_date
            WHERE full_date IN (%s, %s)
            ORDER BY full_date
            """,
            (TEST_DATE_SUMMER, TEST_DATE_WINTER),
        )
        assert cursor.fetchall() == [
            (20990115, "Verano", False),
            (20990718, "Invierno", True),
        ]

        cursor.execute(
            """
            SELECT COUNT(*), SUM(demand_mwh)
            FROM analytics.fact_hourly_demand
            WHERE province_key = %s
            """,
            (province_id,),
        )
        assert cursor.fetchone() == (2, Decimal("325.75"))


def test_validate_analytics_fails_on_row_count_mismatch(
    connection: psycopg.Connection[TupleRow],
) -> None:
    """Validation raises a database error if analytics fact count diverges from core."""
    province_id = _seed_core_sample(connection)
    load_sql = LOAD_SQL_PATH.read_text(encoding="utf-8")
    validate_sql = VALIDATE_SQL_PATH.read_text(encoding="utf-8")

    with connection.cursor() as cursor:
        cursor.execute(load_sql)
        cursor.execute(
            """
            DELETE FROM analytics.fact_hourly_demand
            WHERE province_key = %s AND date_key = 20990115
            """,
            (province_id,),
        )
        with pytest.raises(psycopg.errors.RaiseException, match="Row count mismatch"):
            cursor.execute(validate_sql)
