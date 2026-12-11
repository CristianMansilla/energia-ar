"""Integration tests for CAMMESA hourly demand bulk loading."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import psycopg
import pytest
from psycopg.rows import TupleRow

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.ingestion.cammesa.hourly_demand import (
    HourlyDemandRecord,
)
from energia_ar.ingestion.cammesa.hourly_demand_loader import (
    load_hourly_demand,
)
from energia_ar.ingestion.file_registry import register_source_file
from energia_ar.ingestion.run_manager import start_ingestion_run

pytestmark = pytest.mark.integration


@pytest.fixture
def connection() -> Iterator[psycopg.Connection[TupleRow]]:
    """Provide a database connection with automatic rollback."""
    database_connection = create_connection(DatabaseSettings.from_env())

    try:
        yield database_connection
    finally:
        database_connection.rollback()
        database_connection.close()


@pytest.fixture
def run_id(
    connection: psycopg.Connection[TupleRow],
    tmp_path: Path,
) -> int:
    """Create an isolated ingestion execution."""
    source_file = tmp_path / "hourly_demand_test.xlsx"
    source_file.write_bytes(b"hourly demand integration test")

    file_id = register_source_file(
        connection,
        "CAMMESA",
        source_file,
    )

    return start_ingestion_run(
        connection,
        file_id,
        "hourly_demand_integration_test",
    )


@pytest.fixture
def record() -> HourlyDemandRecord:
    """Provide a valid hourly electricity demand observation."""
    return HourlyDemandRecord(
        source_row_number=5,
        reporting_date=date(2023, 1, 1),
        reporting_hour=1,
        province_name="CORRIENTES",
        demand_mwh=Decimal("396.349"),
    )


def test_load_hourly_demand(
    connection: psycopg.Connection[TupleRow],
    run_id: int,
    record: HourlyDemandRecord,
) -> None:
    """Verify that COPY persists the expected record."""
    rows_loaded = load_hourly_demand(
        connection,
        run_id,
        [record],
    )

    assert rows_loaded == 1

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                run_id,
                source_row_number,
                reporting_date,
                reporting_hour,
                province_name,
                demand_mwh
            FROM staging.hourly_demand
            WHERE run_id = %s
            """,
            (run_id,),
        )

        assert cursor.fetchone() == (
            run_id,
            record.source_row_number,
            record.reporting_date,
            record.reporting_hour,
            record.province_name,
            record.demand_mwh,
        )


def test_load_multiple_records(
    connection: psycopg.Connection[TupleRow],
    run_id: int,
    record: HourlyDemandRecord,
) -> None:
    """Verify bulk loading and record counting."""
    records = [
        record,
        replace(record, province_name="CHACO"),
        replace(record, province_name="MISIONES"),
    ]

    rows_loaded = load_hourly_demand(
        connection,
        run_id,
        iter(records),
    )

    assert rows_loaded == 3

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM staging.hourly_demand
            WHERE run_id = %s
            """,
            (run_id,),
        )

        assert cursor.fetchone() == (3,)


def test_load_empty_records(
    connection: psycopg.Connection[TupleRow],
    run_id: int,
) -> None:
    """Verify that an empty iterable loads no records."""
    assert load_hourly_demand(connection, run_id, []) == 0

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM staging.hourly_demand
            WHERE run_id = %s
            """,
            (run_id,),
        )

        assert cursor.fetchone() == (0,)


@pytest.mark.parametrize("invalid_run_id", [0, -1])
def test_reject_invalid_run_id(
    connection: psycopg.Connection[TupleRow],
    record: HourlyDemandRecord,
    invalid_run_id: int,
) -> None:
    """Reject nonpositive ingestion identifiers."""
    with pytest.raises(ValueError, match="must be positive"):
        load_hourly_demand(
            connection,
            invalid_run_id,
            [record],
        )


def test_reject_unknown_run_id(
    connection: psycopg.Connection[TupleRow],
    record: HourlyDemandRecord,
) -> None:
    """Enforce the ingestion execution foreign key."""
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        load_hourly_demand(
            connection,
            9223372036854775807,
            [record],
        )


def test_reject_duplicate_records(
    connection: psycopg.Connection[TupleRow],
    run_id: int,
    record: HourlyDemandRecord,
) -> None:
    """Reject duplicate observations within the same run."""
    with pytest.raises(psycopg.errors.UniqueViolation):
        load_hourly_demand(
            connection,
            run_id,
            [record, record],
        )


@pytest.mark.parametrize("invalid_hour", [0, 25])
def test_reject_invalid_reporting_hour(
    connection: psycopg.Connection[TupleRow],
    run_id: int,
    record: HourlyDemandRecord,
    invalid_hour: int,
) -> None:
    """Enforce the original CAMMESA reporting hour range."""
    invalid_record = replace(
        record,
        reporting_hour=invalid_hour,
    )

    with pytest.raises(psycopg.errors.CheckViolation):
        load_hourly_demand(
            connection,
            run_id,
            [invalid_record],
        )


def test_reject_negative_demand(
    connection: psycopg.Connection[TupleRow],
    run_id: int,
    record: HourlyDemandRecord,
) -> None:
    """Reject negative electricity demand."""
    invalid_record = replace(
        record,
        demand_mwh=Decimal("-1"),
    )

    with pytest.raises(psycopg.errors.CheckViolation):
        load_hourly_demand(
            connection,
            run_id,
            [invalid_record],
        )


def test_failed_load_does_not_leave_partial_records(
    connection: psycopg.Connection[TupleRow],
    run_id: int,
    record: HourlyDemandRecord,
) -> None:
    """Verify atomic loading when PostgreSQL rejects a record."""
    invalid_record = replace(
        record,
        reporting_hour=25,
    )

    with (
        pytest.raises(psycopg.errors.CheckViolation),
        connection.transaction(),
    ):
        load_hourly_demand(
            connection,
            run_id,
            [record, invalid_record],
        )

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM staging.hourly_demand
            WHERE run_id = %s
            """,
            (run_id,),
        )

        assert cursor.fetchone() == (0,)


def test_allow_same_record_in_different_runs(
    connection: psycopg.Connection[TupleRow],
    run_id: int,
    record: HourlyDemandRecord,
) -> None:
    """Preserve independent ingestion execution histories."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT file_id
            FROM metadata.ingestion_runs
            WHERE run_id = %s
            """,
            (run_id,),
        )

        result = cursor.fetchone()

    assert result is not None

    second_run_id = start_ingestion_run(
        connection,
        int(result[0]),
        "hourly_demand_integration_test",
    )

    assert load_hourly_demand(connection, run_id, [record]) == 1

    assert load_hourly_demand(connection, second_run_id, [record]) == 1

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM staging.hourly_demand
            WHERE run_id IN (%s, %s)
            """,
            (run_id, second_run_id),
        )

        assert cursor.fetchone() == (2,)
