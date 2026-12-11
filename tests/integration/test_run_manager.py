"""Integration tests for ingestion execution lifecycle management."""

from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg.rows import TupleRow

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.ingestion.file_registry import register_source_file
from energia_ar.ingestion.run_manager import (
    complete_ingestion_run,
    fail_ingestion_run,
    has_successful_run,
    skip_ingestion_run,
    start_ingestion_run,
)

pytestmark = pytest.mark.integration

PIPELINE_NAME = "test_hourly_demand"


@pytest.fixture
def connection() -> Iterator[psycopg.Connection[TupleRow]]:
    """Provide an isolated database transaction for each test."""
    connection = create_connection(DatabaseSettings.from_env())

    try:
        yield connection
    finally:
        try:
            connection.rollback()
        finally:
            connection.close()


@pytest.fixture
def file_id(
    connection: psycopg.Connection[TupleRow],
    tmp_path: Path,
) -> int:
    """Register a temporary source file for ingestion testing."""
    source_file = tmp_path / f"test_{uuid4().hex}.xlsx"
    source_file.write_bytes(b"test ingestion content")

    return register_source_file(
        connection,
        "CAMMESA",
        source_file,
    )


def test_start_ingestion_run(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
) -> None:
    """Verify that a new execution starts in RUNNING state."""
    run_id = start_ingestion_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT file_id, pipeline_name, status, finished_at
            FROM metadata.ingestion_runs
            WHERE run_id = %s
            """,
            (run_id,),
        )

        assert cursor.fetchone() == (
            file_id,
            PIPELINE_NAME,
            "RUNNING",
            None,
        )


def test_complete_ingestion_run(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
) -> None:
    """Verify successful completion and audit counters."""
    run_id = start_ingestion_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    complete_ingestion_run(
        connection,
        run_id,
        rows_read=100,
        rows_loaded=2200,
    )

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                status,
                rows_read,
                rows_loaded,
                rows_rejected,
                finished_at IS NOT NULL,
                finished_at >= started_at,
                error_message
            FROM metadata.ingestion_runs
            WHERE run_id = %s
            """,
            (run_id,),
        )

        assert cursor.fetchone() == (
            "SUCCESS",
            100,
            2200,
            0,
            True,
            True,
            None,
        )


def test_fail_ingestion_run(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
) -> None:
    """Verify that failures preserve execution audit information."""
    run_id = start_ingestion_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    fail_ingestion_run(
        connection,
        run_id,
        error_message="Invalid Excel structure.",
        rows_read=100,
        rows_rejected=1,
    )

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                status,
                rows_read,
                rows_loaded,
                rows_rejected,
                error_message,
                finished_at IS NOT NULL
            FROM metadata.ingestion_runs
            WHERE run_id = %s
            """,
            (run_id,),
        )

        assert cursor.fetchone() == (
            "FAILED",
            100,
            0,
            1,
            "Invalid Excel structure.",
            True,
        )


def test_skip_ingestion_run(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
) -> None:
    """Verify that skipped executions are recorded."""
    run_id = skip_ingestion_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                status,
                rows_read,
                rows_loaded,
                rows_rejected,
                finished_at IS NOT NULL
            FROM metadata.ingestion_runs
            WHERE run_id = %s
            """,
            (run_id,),
        )

        assert cursor.fetchone() == (
            "SKIPPED",
            0,
            0,
            0,
            True,
        )


def test_successful_run_detection(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
) -> None:
    """Verify detection of previously successful ingestion."""
    assert not has_successful_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    run_id = start_ingestion_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    assert not has_successful_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    complete_ingestion_run(
        connection,
        run_id,
        rows_read=100,
        rows_loaded=2200,
    )

    assert has_successful_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )


def test_failed_run_does_not_prevent_retry(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
) -> None:
    """Verify that a failed execution can be retried."""
    first_run_id = start_ingestion_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    fail_ingestion_run(
        connection,
        first_run_id,
        "Temporary ingestion failure.",
    )

    assert not has_successful_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    second_run_id = start_ingestion_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    assert second_run_id != first_run_id

    complete_ingestion_run(
        connection,
        second_run_id,
        rows_read=100,
        rows_loaded=2200,
    )

    assert has_successful_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )


def test_successful_run_is_pipeline_specific(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
) -> None:
    """Verify that ingestion history is isolated by pipeline."""
    run_id = start_ingestion_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    complete_ingestion_run(
        connection,
        run_id,
        rows_read=100,
        rows_loaded=2200,
    )

    assert has_successful_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    assert not has_successful_run(
        connection,
        file_id,
        "another_pipeline",
    )


def test_skipped_run_is_not_successful(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
) -> None:
    """Verify that skipped runs do not count as successful loads."""
    skip_ingestion_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    assert not has_successful_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )


def test_cannot_complete_finished_run(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
) -> None:
    """Prevent a successful execution from being completed twice."""
    run_id = start_ingestion_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    complete_ingestion_run(
        connection,
        run_id,
        rows_read=100,
        rows_loaded=2200,
    )

    with pytest.raises(ValueError, match="No running ingestion found"):
        complete_ingestion_run(
            connection,
            run_id,
            rows_read=100,
            rows_loaded=2200,
        )


def test_cannot_fail_successful_run(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
) -> None:
    """Prevent changing a successful execution into a failed one."""
    run_id = start_ingestion_run(
        connection,
        file_id,
        PIPELINE_NAME,
    )

    complete_ingestion_run(
        connection,
        run_id,
        rows_read=100,
        rows_loaded=2200,
    )

    with pytest.raises(ValueError, match="No running ingestion found"):
        fail_ingestion_run(
            connection,
            run_id,
            "Unexpected failure.",
        )


def test_cannot_complete_unknown_run(
    connection: psycopg.Connection[TupleRow],
) -> None:
    """Reject completion of a nonexistent execution."""
    with pytest.raises(ValueError, match="No running ingestion found"):
        complete_ingestion_run(
            connection,
            run_id=-1,
            rows_read=0,
            rows_loaded=0,
        )


def test_cannot_fail_unknown_run(
    connection: psycopg.Connection[TupleRow],
) -> None:
    """Reject failure updates for nonexistent executions."""
    with pytest.raises(ValueError, match="No running ingestion found"):
        fail_ingestion_run(
            connection,
            run_id=-1,
            error_message="Unknown execution.",
        )
