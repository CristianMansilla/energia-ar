"""Integration tests for the CAMMESA hourly demand pipeline."""

from collections.abc import Iterator
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from openpyxl import Workbook

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.ingestion.cammesa.hourly_demand import (
    EXPECTED_HEADERS,
    HEADER_ROW,
    PROVINCE_NAMES,
    SHEET_NAME,
    HourlyDemandValidationError,
)
from energia_ar.ingestion.cammesa.hourly_demand_pipeline import (
    PIPELINE_NAME,
    ingest_hourly_demand,
)


@pytest.fixture
def database_settings() -> DatabaseSettings:
    """Load PostgreSQL connection settings."""
    return DatabaseSettings.from_env()


@pytest.fixture
def source_file(
    tmp_path: Path,
    database_settings: DatabaseSettings,
) -> Iterator[Path]:
    """Provide an isolated source file and clean its database records."""
    file_path = tmp_path / f"hourly_demand_{uuid4().hex}.xlsx"

    yield file_path

    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            DELETE FROM staging.hourly_demand
            WHERE run_id IN (
                SELECT r.run_id
                FROM metadata.ingestion_runs r
                JOIN metadata.source_files f
                    ON f.file_id = r.file_id
                WHERE f.file_name = %s
            )
            """,
            (file_path.name,),
        )

        cursor.execute(
            """
            DELETE FROM metadata.ingestion_runs
            WHERE file_id IN (
                SELECT file_id
                FROM metadata.source_files
                WHERE file_name = %s
            )
            """,
            (file_path.name,),
        )

        cursor.execute(
            """
            DELETE FROM metadata.source_files
            WHERE file_name = %s
            """,
            (file_path.name,),
        )


def create_workbook(
    file_path: Path,
    hours: tuple[int, ...] = (1,),
    demand: int = 10,
) -> None:
    """Create a representative CAMMESA Excel workbook."""
    workbook = Workbook()
    sheet = workbook.active

    assert sheet is not None

    sheet.title = SHEET_NAME

    for _ in range(HEADER_ROW - 1):
        sheet.append([None])

    sheet.append(list(EXPECTED_HEADERS))

    for hour in hours:
        sheet.append(
            [
                2023,
                "ENERO",
                1,
                1,
                "DOMINGO",
                "DOMINGO",
                datetime(2023, 1, 1),
                hour,
                *([demand] * len(PROVINCE_NAMES)),
                demand * len(PROVINCE_NAMES),
            ]
        )

    workbook.save(file_path)
    workbook.close()


@pytest.mark.integration
def test_successful_ingestion(
    database_settings: DatabaseSettings,
    source_file: Path,
) -> None:
    """Verify the complete extraction and loading process."""
    create_workbook(source_file)

    result = ingest_hourly_demand(
        database_settings,
        source_file,
    )

    assert result.status == "SUCCESS"
    assert result.rows_read == 22
    assert result.rows_loaded == 22
    assert result.rows_rejected == 0

    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            SELECT status, rows_read, rows_loaded, rows_rejected
            FROM metadata.ingestion_runs
            WHERE run_id = %s
            """,
            (result.run_id,),
        )

        assert cursor.fetchone() == ("SUCCESS", 22, 22, 0)

        cursor.execute(
            """
            SELECT COUNT(*), SUM(demand_mwh)
            FROM staging.hourly_demand
            WHERE run_id = %s
            """,
            (result.run_id,),
        )

        assert cursor.fetchone() == (22, Decimal("220"))


@pytest.mark.integration
def test_ingestion_is_idempotent(
    database_settings: DatabaseSettings,
    source_file: Path,
) -> None:
    """Verify that processing the same file does not duplicate data."""
    create_workbook(source_file)

    first = ingest_hourly_demand(database_settings, source_file)
    second = ingest_hourly_demand(database_settings, source_file)

    assert first.status == "SUCCESS"
    assert second.status == "SKIPPED"

    assert first.file_id == second.file_id
    assert first.run_id != second.run_id
    assert second.rows_loaded == 0

    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM staging.hourly_demand
            WHERE run_id IN (%s, %s)
            """,
            (first.run_id, second.run_id),
        )

        assert cursor.fetchone() == (22,)


@pytest.mark.integration
def test_modified_file_creates_new_version(
    database_settings: DatabaseSettings,
    source_file: Path,
) -> None:
    """Verify that a modified file can be processed again."""
    create_workbook(source_file, demand=10)

    first = ingest_hourly_demand(database_settings, source_file)

    create_workbook(source_file, demand=20)

    second = ingest_hourly_demand(database_settings, source_file)

    assert first.status == "SUCCESS"
    assert second.status == "SUCCESS"
    assert first.file_id != second.file_id
    assert first.run_id != second.run_id
    assert second.rows_loaded == 22


@pytest.mark.integration
def test_failed_ingestion_rolls_back_data(
    database_settings: DatabaseSettings,
    source_file: Path,
) -> None:
    """Verify that invalid data does not leave partial staging records."""
    create_workbook(source_file, hours=(1, 25))

    with pytest.raises(HourlyDemandValidationError):
        ingest_hourly_demand(database_settings, source_file)

    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            SELECT r.run_id, r.status, r.rows_loaded, r.error_message
            FROM metadata.ingestion_runs r
            JOIN metadata.source_files f
                ON f.file_id = r.file_id
            WHERE f.file_name = %s
                AND r.pipeline_name = %s
            """,
            (source_file.name, PIPELINE_NAME),
        )

        result = cursor.fetchone()

        assert result is not None
        assert result[1] == "FAILED"
        assert result[2] == 0
        assert result[3] is not None

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM staging.hourly_demand
            WHERE run_id = %s
            """,
            (result[0],),
        )

        assert cursor.fetchone() == (0,)


@pytest.mark.integration
def test_empty_workbook_is_rejected(
    database_settings: DatabaseSettings,
    source_file: Path,
) -> None:
    """Verify that an empty dataset is not marked as successful."""
    create_workbook(source_file, hours=())

    with pytest.raises(ValueError, match="no demand records"):
        ingest_hourly_demand(database_settings, source_file)

    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            SELECT r.status, r.rows_loaded
            FROM metadata.ingestion_runs r
            JOIN metadata.source_files f
                ON f.file_id = r.file_id
            WHERE f.file_name = %s
            """,
            (source_file.name,),
        )

        assert cursor.fetchone() == ("FAILED", 0)
