"""Integration tests for normalized CAMMESA hourly demand."""

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from typing import Final
from uuid import uuid4

import psycopg
import pytest
from psycopg.rows import TupleRow

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.transformations.hourly_demand import (
    PIPELINE_NAME,
    SOURCE_CODE,
    transform_hourly_demand,
)

pytestmark = pytest.mark.integration

TEST_DATE: Final[date] = date(2099, 1, 1)
TEST_PROVINCE_CODE: Final[str] = "TCORE"
TEST_PROVINCE_NAME: Final[str] = "Test Core Province"
TEST_ALIAS: Final[str] = "TEST CORE PROVINCE"
SECOND_ALIAS: Final[str] = "TEST CORE SECOND ALIAS"

BASE_TIME: Final[datetime] = datetime(2099, 1, 2, tzinfo=UTC)

DemandRecord = tuple[str, date, int, Decimal]


@pytest.fixture
def connection() -> Iterator[psycopg.Connection[TupleRow]]:
    """Isolate transformation tests using an external transaction."""
    database_connection = create_connection(
        DatabaseSettings.from_env(),
    )

    try:
        with database_connection.cursor() as cursor:
            # Temporarily exclude existing successful CAMMESA runs.
            # The original statuses are restored by the final rollback.
            cursor.execute(
                """
                UPDATE metadata.ingestion_runs r
                SET status = 'SKIPPED'
                FROM metadata.source_files f
                JOIN metadata.data_sources s
                    ON s.source_id = f.source_id
                WHERE r.file_id = f.file_id
                    AND s.source_code = %s
                    AND r.pipeline_name = %s
                    AND r.status = 'SUCCESS'
                """,
                (SOURCE_CODE, PIPELINE_NAME),
            )

        yield database_connection

    finally:
        database_connection.rollback()
        database_connection.close()


@pytest.fixture
def source_id(
    connection: psycopg.Connection[TupleRow],
) -> int:
    """Resolve the registered CAMMESA source."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT source_id
            FROM metadata.data_sources
            WHERE source_code = %s
            """,
            (SOURCE_CODE,),
        )

        result = cursor.fetchone()

    assert result is not None

    return int(result[0])


@pytest.fixture
def province_id(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
) -> int:
    """Create a synthetic province and its source aliases."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO core.provinces (
                province_code,
                province_name
            )
            VALUES (%s, %s)
            RETURNING province_id
            """,
            (TEST_PROVINCE_CODE, TEST_PROVINCE_NAME),
        )

        result = cursor.fetchone()

        assert result is not None

        internal_id = int(result[0])

        cursor.executemany(
            """
            INSERT INTO core.province_aliases (
                source_id,
                source_province_name,
                province_code
            )
            VALUES (%s, %s, %s)
            """,
            [
                (
                    source_id,
                    TEST_ALIAS,
                    TEST_PROVINCE_CODE,
                ),
                (
                    source_id,
                    SECOND_ALIAS,
                    TEST_PROVINCE_CODE,
                ),
            ],
        )

    return internal_id


def create_ingestion_run(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    records: list[DemandRecord],
    *,
    status: str = "SUCCESS",
    finished_at: datetime = BASE_TIME,
    pipeline_name: str = PIPELINE_NAME,
) -> tuple[int, list[int]]:
    """Create an isolated ingestion execution and staging records."""
    identifier = uuid4().hex
    file_name = f"test_core_{identifier}.xlsx"
    checksum = sha256(identifier.encode()).hexdigest()

    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO metadata.source_files (
                source_id,
                file_name,
                file_path,
                sha256,
                size_bytes
            )
            VALUES (%s, %s, %s, %s, %s)
            RETURNING file_id
            """,
            (
                source_id,
                file_name,
                file_name,
                checksum,
                100,
            ),
        )

        file_result = cursor.fetchone()

        assert file_result is not None

        file_id = int(file_result[0])

        cursor.execute(
            """
            INSERT INTO metadata.ingestion_runs (
                file_id,
                pipeline_name,
                status,
                started_at,
                finished_at,
                rows_read,
                rows_loaded,
                rows_rejected
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING run_id
            """,
            (
                file_id,
                pipeline_name,
                status,
                finished_at - timedelta(seconds=1),
                None if status == "RUNNING" else finished_at,
                len(records),
                len(records),
                0,
            ),
        )

        run_result = cursor.fetchone()

        assert run_result is not None

        run_id = int(run_result[0])

        staging_ids: list[int] = []

        for row_number, record in enumerate(records, start=5):
            province_name, reporting_date, reporting_hour, demand = record

            cursor.execute(
                """
                INSERT INTO staging.hourly_demand (
                    run_id,
                    source_row_number,
                    reporting_date,
                    reporting_hour,
                    province_name,
                    demand_mwh
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING staging_id
                """,
                (
                    run_id,
                    row_number,
                    reporting_date,
                    reporting_hour,
                    province_name,
                    demand,
                ),
            )

            staging_result = cursor.fetchone()

            assert staging_result is not None

            staging_ids.append(int(staging_result[0]))

    return run_id, staging_ids


def make_record(
    demand: str = "100.125",
    *,
    alias: str = TEST_ALIAS,
    reporting_date: date = TEST_DATE,
    reporting_hour: int = 1,
) -> DemandRecord:
    """Build a synthetic hourly demand observation."""
    return (
        alias,
        reporting_date,
        reporting_hour,
        Decimal(demand),
    )


def get_core_records(
    connection: psycopg.Connection[TupleRow],
    province_id: int,
) -> list[TupleRow]:
    """Retrieve normalized observations for the synthetic province."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                hourly_demand_id,
                reporting_date,
                reporting_hour,
                demand_mwh,
                staging_id,
                created_at,
                updated_at
            FROM core.hourly_demand
            WHERE province_id = %s
            ORDER BY reporting_date, reporting_hour
            """,
            (province_id,),
        )

        return cursor.fetchall()


def test_successful_transformation(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Verify successful normalization and exact value preservation."""
    _, staging_ids = create_ingestion_run(
        connection,
        source_id,
        [
            make_record("100.125", reporting_hour=1),
            make_record("200.375", reporting_hour=24),
        ],
    )

    result = transform_hourly_demand(connection)

    assert result.source_records == 2
    assert result.selected_records == 2
    assert result.rows_affected == 2
    assert result.rows_unchanged == 0

    records = get_core_records(connection, province_id)

    assert len(records) == 2

    assert records[0][1:5] == (
        TEST_DATE,
        1,
        Decimal("100.125"),
        staging_ids[0],
    )

    assert records[1][1:5] == (
        TEST_DATE,
        24,
        Decimal("200.375"),
        staging_ids[1],
    )


def test_transformation_is_idempotent(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Verify that repeated transformations do not modify existing rows."""
    create_ingestion_run(
        connection,
        source_id,
        [make_record()],
    )

    first = transform_hourly_demand(connection)

    initial_records = get_core_records(
        connection,
        province_id,
    )

    second = transform_hourly_demand(connection)

    assert first.rows_affected == 1
    assert second.source_records == 1
    assert second.selected_records == 1
    assert second.rows_affected == 0
    assert second.rows_unchanged == 1

    assert (
        get_core_records(
            connection,
            province_id,
        )
        == initial_records
    )


def test_new_version_updates_observation(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Verify that a newer version updates an existing observation."""
    create_ingestion_run(
        connection,
        source_id,
        [make_record("100")],
    )

    transform_hourly_demand(connection)

    original = get_core_records(
        connection,
        province_id,
    )[0]

    _, staging_ids = create_ingestion_run(
        connection,
        source_id,
        [make_record("250.75")],
        finished_at=BASE_TIME + timedelta(days=1),
    )

    result = transform_hourly_demand(connection)

    assert result.source_records == 2
    assert result.selected_records == 1
    assert result.rows_affected == 1
    assert result.rows_unchanged == 0

    records = get_core_records(connection, province_id)

    assert len(records) == 1

    updated = records[0]

    # Preserve the internal identifier.
    assert updated[0] == original[0]

    # Update the value and its staging lineage.
    assert updated[3] == Decimal("250.75")
    assert updated[4] == staging_ids[0]

    # Preserve the original creation timestamp.
    assert updated[5] == original[5]


def test_same_value_updates_staging_lineage(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Verify that a new source version updates staging lineage."""
    create_ingestion_run(
        connection,
        source_id,
        [make_record("100")],
    )

    transform_hourly_demand(connection)

    _, staging_ids = create_ingestion_run(
        connection,
        source_id,
        [make_record("100")],
        finished_at=BASE_TIME + timedelta(days=1),
    )

    result = transform_hourly_demand(connection)

    assert result.selected_records == 1
    assert result.rows_affected == 1

    records = get_core_records(connection, province_id)

    assert len(records) == 1
    assert records[0][3] == Decimal("100")
    assert records[0][4] == staging_ids[0]


def test_latest_finished_run_has_priority(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Verify that completion time has priority over insertion order."""
    _, newest_staging_ids = create_ingestion_run(
        connection,
        source_id,
        [make_record("300")],
        finished_at=BASE_TIME + timedelta(days=2),
    )

    create_ingestion_run(
        connection,
        source_id,
        [make_record("100")],
        finished_at=BASE_TIME,
    )

    result = transform_hourly_demand(connection)

    assert result.source_records == 2
    assert result.selected_records == 1

    records = get_core_records(connection, province_id)

    assert len(records) == 1
    assert records[0][3] == Decimal("300")
    assert records[0][4] == newest_staging_ids[0]


def test_run_id_breaks_finished_at_ties(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Verify deterministic selection when completion times are equal."""
    first_run, _ = create_ingestion_run(
        connection,
        source_id,
        [make_record("100")],
    )

    second_run, staging_ids = create_ingestion_run(
        connection,
        source_id,
        [make_record("200")],
    )

    assert second_run > first_run

    result = transform_hourly_demand(connection)

    assert result.source_records == 2
    assert result.selected_records == 1

    records = get_core_records(connection, province_id)

    assert len(records) == 1
    assert records[0][3] == Decimal("200")
    assert records[0][4] == staging_ids[0]


def test_overlapping_versions_preserve_history(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Verify selection across overlapping and nonoverlapping periods."""
    create_ingestion_run(
        connection,
        source_id,
        [
            make_record("100", reporting_hour=1),
            make_record("200", reporting_hour=2),
        ],
    )

    create_ingestion_run(
        connection,
        source_id,
        [
            make_record("250", reporting_hour=2),
            make_record("300", reporting_hour=3),
        ],
        finished_at=BASE_TIME + timedelta(days=1),
    )

    result = transform_hourly_demand(connection)

    assert result.source_records == 4
    assert result.selected_records == 3
    assert result.rows_affected == 3
    assert result.rows_unchanged == 0

    records = get_core_records(connection, province_id)

    assert [(row[2], row[3]) for row in records] == [
        (1, Decimal("100")),
        (2, Decimal("250")),
        (3, Decimal("300")),
    ]


@pytest.mark.parametrize(
    "status",
    ["FAILED", "RUNNING", "SKIPPED"],
)
def test_ignore_unsuccessful_ingestion_runs(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
    status: str,
) -> None:
    """Verify that only successful ingestion runs are transformed."""
    _, staging_ids = create_ingestion_run(
        connection,
        source_id,
        [make_record("100")],
    )

    create_ingestion_run(
        connection,
        source_id,
        [
            make_record("999"),
            make_record("888", reporting_hour=2),
        ],
        status=status,
        finished_at=BASE_TIME + timedelta(days=1),
    )

    result = transform_hourly_demand(connection)

    assert result.source_records == 1
    assert result.selected_records == 1
    assert result.rows_affected == 1

    records = get_core_records(connection, province_id)

    assert len(records) == 1
    assert records[0][3] == Decimal("100")
    assert records[0][4] == staging_ids[0]


def test_ignore_other_pipeline(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Verify that records from unrelated pipelines are excluded."""
    create_ingestion_run(
        connection,
        source_id,
        [make_record("100")],
    )

    create_ingestion_run(
        connection,
        source_id,
        [make_record("999")],
        pipeline_name="another_test_pipeline",
        finished_at=BASE_TIME + timedelta(days=1),
    )

    result = transform_hourly_demand(connection)

    assert result.source_records == 1
    assert result.selected_records == 1

    records = get_core_records(connection, province_id)

    assert len(records) == 1
    assert records[0][3] == Decimal("100")


def test_ignore_other_data_source(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Verify that observations from other providers are excluded."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO metadata.data_sources (
                source_code,
                source_name
            )
            VALUES (%s, %s)
            RETURNING source_id
            """,
            ("TEST_CORE_SOURCE", "Test Core Source"),
        )

        source_result = cursor.fetchone()

        assert source_result is not None

        other_source_id = int(source_result[0])

    create_ingestion_run(
        connection,
        source_id,
        [make_record("100")],
    )

    create_ingestion_run(
        connection,
        other_source_id,
        [make_record("999")],
        finished_at=BASE_TIME + timedelta(days=1),
    )

    result = transform_hourly_demand(connection)

    assert result.source_records == 1
    assert result.selected_records == 1

    records = get_core_records(connection, province_id)

    assert len(records) == 1
    assert records[0][3] == Decimal("100")


def test_reject_unmapped_province(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Reject observations without a canonical geographic mapping."""
    create_ingestion_run(
        connection,
        source_id,
        [
            make_record("100"),
            make_record(
                "200",
                alias="UNKNOWN TEST PROVINCE",
            ),
        ],
    )

    with pytest.raises(
        ValueError,
        match="Unmapped CAMMESA provinces: UNKNOWN TEST PROVINCE",
    ):
        transform_hourly_demand(connection)

    assert (
        get_core_records(
            connection,
            province_id,
        )
        == []
    )


def test_reject_duplicate_canonical_observation(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Reject multiple aliases resolving to the same observation."""
    create_ingestion_run(
        connection,
        source_id,
        [
            make_record("100", alias=TEST_ALIAS),
            make_record("200", alias=SECOND_ALIAS),
        ],
    )

    with pytest.raises(
        ValueError,
        match="Multiple source records resolve",
    ):
        transform_hourly_demand(connection)

    assert (
        get_core_records(
            connection,
            province_id,
        )
        == []
    )


def test_reject_missing_successful_records(
    connection: psycopg.Connection[TupleRow],
) -> None:
    """Reject transformation when no successful records are available."""
    with pytest.raises(
        ValueError,
        match="No successful CAMMESA hourly demand records found",
    ):
        transform_hourly_demand(connection)


def test_failed_transformation_preserves_existing_data(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Verify that a failed transformation preserves existing records."""
    create_ingestion_run(
        connection,
        source_id,
        [make_record("100")],
    )

    transform_hourly_demand(connection)

    initial_records = get_core_records(
        connection,
        province_id,
    )

    create_ingestion_run(
        connection,
        source_id,
        [
            make_record("999"),
            make_record(
                "888",
                alias="UNKNOWN TEST PROVINCE",
                reporting_hour=2,
            ),
        ],
        finished_at=BASE_TIME + timedelta(days=1),
    )

    with pytest.raises(
        ValueError,
        match="Unmapped CAMMESA provinces",
    ):
        transform_hourly_demand(connection)

    assert (
        get_core_records(
            connection,
            province_id,
        )
        == initial_records
    )


def test_transformation_can_be_rolled_back(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    province_id: int,
) -> None:
    """Verify that the transformation respects external transactions."""
    create_ingestion_run(
        connection,
        source_id,
        [make_record()],
    )

    with (
        pytest.raises(RuntimeError, match="Force rollback"),
        connection.transaction(),
    ):
        result = transform_hourly_demand(connection)

        assert result.rows_affected == 1

        assert len(get_core_records(connection, province_id)) == 1

        raise RuntimeError("Force rollback")

    assert (
        get_core_records(
            connection,
            province_id,
        )
        == []
    )
