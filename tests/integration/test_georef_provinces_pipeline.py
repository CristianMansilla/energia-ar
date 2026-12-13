"""Integration tests for the Georef province ingestion pipeline."""

import json
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from psycopg import Connection

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.ingestion.georef import provinces_pipeline
from energia_ar.ingestion.georef.provinces import ProvinceRecord
from energia_ar.ingestion.georef.provinces_loader import load_provinces
from energia_ar.ingestion.georef.provinces_pipeline import (
    PIPELINE_NAME,
    ingest_provinces,
)

pytestmark = pytest.mark.integration

TEST_PROVINCE_CODES = tuple(f"{number:02d}" for number in range(1, 48, 2))


@pytest.fixture
def database_settings() -> DatabaseSettings:
    """Load PostgreSQL connection settings."""
    return DatabaseSettings.from_env()


@pytest.fixture
def source_file(
    tmp_path: Path,
    database_settings: DatabaseSettings,
) -> Iterator[Path]:
    """Provide an isolated source file and clean committed test data."""
    file_path = tmp_path / f"georef_{uuid4().hex}.json"

    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.provinces
            WHERE province_code = ANY(%s)
            """,
            (list(TEST_PROVINCE_CODES),),
        )

        assert cursor.fetchone() == (0,), "Synthetic province codes already exist in the database."

    yield file_path

    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            DELETE FROM core.provinces
            WHERE province_code = ANY(%s)
                AND LEFT(province_name, LENGTH(%s)) = %s
            """,
            (
                list(TEST_PROVINCE_CODES),
                file_path.stem,
                file_path.stem,
            ),
        )

        cursor.execute(
            """
            DELETE FROM metadata.ingestion_runs
            WHERE file_id IN (
                SELECT f.file_id
                FROM metadata.source_files f
                JOIN metadata.data_sources s
                    ON s.source_id = f.source_id
                WHERE f.file_name = %s
                    AND s.source_code = 'GEOREF'
            )
            """,
            (file_path.name,),
        )

        cursor.execute(
            """
            DELETE FROM metadata.source_files
            WHERE file_name = %s
                AND source_id IN (
                    SELECT source_id
                    FROM metadata.data_sources
                    WHERE source_code = 'GEOREF'
                )
            """,
            (file_path.name,),
        )


def create_catalog(
    file_path: Path,
    *,
    version: int = 1,
    count: int = 24,
) -> None:
    """Create a synthetic Georef-compatible catalog."""
    provinces = [
        {
            "id": code,
            "nombre": f"{file_path.stem} Province {code} V{version}",
        }
        for code in TEST_PROVINCE_CODES[:count]
    ]

    payload = {
        "cantidad": len(provinces),
        "inicio": 0,
        "provincias": provinces,
        "total": len(provinces),
    }

    file_path.write_text(
        json.dumps(payload, ensure_ascii=False),
        encoding="utf-8",
    )


def count_test_provinces(
    database_settings: DatabaseSettings,
) -> int:
    """Count synthetic provinces currently persisted."""
    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.provinces
            WHERE province_code = ANY(%s)
            """,
            (list(TEST_PROVINCE_CODES),),
        )

        result = cursor.fetchone()

    assert result is not None

    return int(result[0])


def get_run_results(
    database_settings: DatabaseSettings,
    source_file: Path,
) -> list[tuple[Any, ...]]:
    """Retrieve ingestion audit records for a test source."""
    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            SELECT
                r.status,
                r.rows_read,
                r.rows_loaded,
                r.rows_rejected,
                r.error_message
            FROM metadata.ingestion_runs r
            JOIN metadata.source_files f
                ON f.file_id = r.file_id
            JOIN metadata.data_sources s
                ON s.source_id = f.source_id
            WHERE f.file_name = %s
                AND r.pipeline_name = %s
                AND s.source_code = 'GEOREF'
            ORDER BY r.run_id
            """,
            (source_file.name, PIPELINE_NAME),
        )

        return cursor.fetchall()


def test_successful_ingestion(
    database_settings: DatabaseSettings,
    source_file: Path,
) -> None:
    """Verify the complete Georef ingestion process."""
    create_catalog(source_file)

    result = ingest_provinces(
        database_settings,
        source_file,
    )

    assert result.status == "SUCCESS"
    assert result.file_id > 0
    assert result.run_id > 0
    assert result.rows_read == 24
    assert result.rows_loaded == 24
    assert result.rows_rejected == 0

    assert count_test_provinces(database_settings) == 24

    assert get_run_results(
        database_settings,
        source_file,
    ) == [
        ("SUCCESS", 24, 24, 0, None),
    ]


def test_ingestion_is_idempotent(
    database_settings: DatabaseSettings,
    source_file: Path,
) -> None:
    """Verify that an already processed file is skipped."""
    create_catalog(source_file)

    first = ingest_provinces(database_settings, source_file)
    second = ingest_provinces(database_settings, source_file)

    assert first.status == "SUCCESS"
    assert second.status == "SKIPPED"

    assert first.file_id == second.file_id
    assert first.run_id != second.run_id

    assert second.rows_read == 0
    assert second.rows_loaded == 0
    assert second.rows_rejected == 0

    assert count_test_provinces(database_settings) == 24

    assert get_run_results(
        database_settings,
        source_file,
    ) == [
        ("SUCCESS", 24, 24, 0, None),
        ("SKIPPED", 0, 0, 0, None),
    ]


def test_modified_file_updates_catalog(
    database_settings: DatabaseSettings,
    source_file: Path,
) -> None:
    """Verify that a new file version preserves province identifiers."""
    create_catalog(source_file, version=1)

    first = ingest_provinces(database_settings, source_file)

    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            SELECT province_code, province_id
            FROM core.provinces
            WHERE province_code = ANY(%s)
            ORDER BY province_code
            """,
            (list(TEST_PROVINCE_CODES),),
        )

        initial_ids = cursor.fetchall()

    assert len(initial_ids) == 24

    create_catalog(source_file, version=2)

    second = ingest_provinces(database_settings, source_file)

    assert first.status == "SUCCESS"
    assert second.status == "SUCCESS"
    assert first.file_id != second.file_id
    assert first.run_id != second.run_id
    assert second.rows_loaded == 24

    with (
        create_connection(database_settings) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            SELECT province_code, province_id
            FROM core.provinces
            WHERE province_code = ANY(%s)
            ORDER BY province_code
            """,
            (list(TEST_PROVINCE_CODES),),
        )

        assert cursor.fetchall() == initial_ids

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.provinces
            WHERE province_code = ANY(%s)
                AND RIGHT(province_name, 2) = 'V2'
            """,
            (list(TEST_PROVINCE_CODES),),
        )

        assert cursor.fetchone() == (24,)

    assert count_test_provinces(database_settings) == 24


def test_invalid_json_is_rejected(
    database_settings: DatabaseSettings,
    source_file: Path,
) -> None:
    """Verify that malformed JSON is recorded as failed."""
    source_file.write_text("{invalid json", encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        ingest_provinces(database_settings, source_file)

    assert count_test_provinces(database_settings) == 0

    runs = get_run_results(database_settings, source_file)

    assert len(runs) == 1
    assert runs[0][:4] == ("FAILED", 0, 0, 0)
    assert runs[0][4] is not None
    assert "JSONDecodeError" in runs[0][4]


def test_incomplete_catalog_is_rejected(
    database_settings: DatabaseSettings,
    source_file: Path,
) -> None:
    """Verify that an incomplete catalog is not persisted."""
    create_catalog(source_file, count=23)

    with pytest.raises(ValueError, match="Expected 24 jurisdictions"):
        ingest_provinces(database_settings, source_file)

    assert count_test_provinces(database_settings) == 0

    runs = get_run_results(database_settings, source_file)

    assert len(runs) == 1
    assert runs[0][:4] == ("FAILED", 0, 0, 0)
    assert runs[0][4] is not None


def test_failed_ingestion_rolls_back_data(
    database_settings: DatabaseSettings,
    source_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify rollback when an error occurs after database loading."""
    create_catalog(source_file)

    def failing_loader(
        connection: Connection[Any],
        records: Sequence[ProvinceRecord],
    ) -> int:
        load_provinces(connection, records)

        raise RuntimeError("Simulated loader failure.")

    monkeypatch.setattr(
        provinces_pipeline,
        "load_provinces",
        failing_loader,
    )

    with pytest.raises(RuntimeError, match="Simulated loader failure"):
        ingest_provinces(database_settings, source_file)

    assert count_test_provinces(database_settings) == 0

    runs = get_run_results(database_settings, source_file)

    assert len(runs) == 1
    assert runs[0][:4] == ("FAILED", 24, 0, 0)
    assert runs[0][4] is not None
    assert "Simulated loader failure" in runs[0][4]


def test_inconsistent_loaded_count_is_rejected(
    database_settings: DatabaseSettings,
    source_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify rollback when the loader returns an inconsistent count."""
    create_catalog(source_file)

    def inconsistent_loader(
        connection: Connection[Any],
        records: Sequence[ProvinceRecord],
    ) -> int:
        rows_loaded = load_provinces(connection, records)

        return rows_loaded - 1

    monkeypatch.setattr(
        provinces_pipeline,
        "load_provinces",
        inconsistent_loader,
    )

    with pytest.raises(
        ValueError,
        match="does not match the number of extracted records",
    ):
        ingest_provinces(database_settings, source_file)

    assert count_test_provinces(database_settings) == 0

    runs = get_run_results(database_settings, source_file)

    assert len(runs) == 1
    assert runs[0][:4] == ("FAILED", 24, 0, 0)
    assert runs[0][4] is not None


def test_failed_ingestion_can_be_retried(
    database_settings: DatabaseSettings,
    source_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify that a failed file version can be processed again."""
    create_catalog(source_file)

    def failing_loader(
        connection: Connection[Any],
        records: Sequence[ProvinceRecord],
    ) -> int:
        load_provinces(connection, records)

        raise RuntimeError("Temporary ingestion failure.")

    with monkeypatch.context() as patch:
        patch.setattr(
            provinces_pipeline,
            "load_provinces",
            failing_loader,
        )

        with pytest.raises(
            RuntimeError,
            match="Temporary ingestion failure",
        ):
            ingest_provinces(database_settings, source_file)

    assert count_test_provinces(database_settings) == 0

    result = ingest_provinces(database_settings, source_file)

    assert result.status == "SUCCESS"
    assert result.rows_loaded == 24

    assert count_test_provinces(database_settings) == 24

    runs = get_run_results(database_settings, source_file)

    assert len(runs) == 2
    assert runs[0][:4] == ("FAILED", 24, 0, 0)
    assert runs[1] == ("SUCCESS", 24, 24, 0, None)
