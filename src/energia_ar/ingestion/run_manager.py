"""Manage ingestion pipeline execution lifecycle and audit metadata."""

import psycopg
from psycopg.rows import TupleRow


def has_successful_run(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
    pipeline_name: str,
) -> bool:
    """Check whether a file was successfully processed by a pipeline."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM metadata.ingestion_runs
                WHERE file_id = %s
                    AND pipeline_name = %s
                    AND status = 'SUCCESS'
            )
            """,
            (file_id, pipeline_name),
        )

        result = cursor.fetchone()

        if result is None:
            raise RuntimeError("Unable to check ingestion history.")

        return bool(result[0])


def start_ingestion_run(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
    pipeline_name: str,
) -> int:
    """Register a new running ingestion execution."""
    if not pipeline_name.strip():
        raise ValueError("Pipeline name must not be empty.")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO metadata.ingestion_runs (
                file_id,
                pipeline_name,
                status
            )
            VALUES (%s, %s, 'RUNNING')
            RETURNING run_id
            """,
            (file_id, pipeline_name),
        )

        result = cursor.fetchone()

        if result is None:
            raise RuntimeError("Unable to start ingestion run.")

        return int(result[0])


def complete_ingestion_run(
    connection: psycopg.Connection[TupleRow],
    run_id: int,
    rows_read: int,
    rows_loaded: int,
    rows_rejected: int = 0,
) -> None:
    """Mark a running ingestion execution as successful."""
    if min(rows_read, rows_loaded, rows_rejected) < 0:
        raise ValueError("Ingestion counters must not be negative.")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE metadata.ingestion_runs
            SET status = 'SUCCESS',
                finished_at = clock_timestamp(),
                rows_read = %s,
                rows_loaded = %s,
                rows_rejected = %s,
                error_message = NULL
            WHERE run_id = %s
                AND status = 'RUNNING'
            """,
            (
                rows_read,
                rows_loaded,
                rows_rejected,
                run_id,
            ),
        )

        if cursor.rowcount != 1:
            raise ValueError(f"No running ingestion found: {run_id}")


def fail_ingestion_run(
    connection: psycopg.Connection[TupleRow],
    run_id: int,
    error_message: str,
    rows_read: int = 0,
    rows_rejected: int = 0,
) -> None:
    """Mark a running ingestion execution as failed."""
    if not error_message.strip():
        raise ValueError("Error message must not be empty.")

    if min(rows_read, rows_rejected) < 0:
        raise ValueError("Ingestion counters must not be negative.")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE metadata.ingestion_runs
            SET status = 'FAILED',
                finished_at = clock_timestamp(),
                rows_read = %s,
                rows_loaded = 0,
                rows_rejected = %s,
                error_message = %s
            WHERE run_id = %s
                AND status = 'RUNNING'
            """,
            (
                rows_read,
                rows_rejected,
                error_message,
                run_id,
            ),
        )

        if cursor.rowcount != 1:
            raise ValueError(f"No running ingestion found: {run_id}")


def skip_ingestion_run(
    connection: psycopg.Connection[TupleRow],
    file_id: int,
    pipeline_name: str,
) -> int:
    """Register an ingestion execution skipped by the caller."""
    if not pipeline_name.strip():
        raise ValueError("Pipeline name must not be empty.")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO metadata.ingestion_runs (
                file_id,
                pipeline_name,
                status,
                started_at,
                finished_at
            )
            VALUES (
                %s,
                %s,
                'SKIPPED',
                CURRENT_TIMESTAMP,
                clock_timestamp()
            )
            RETURNING run_id
            """,
            (file_id, pipeline_name),
        )

        result = cursor.fetchone()

        if result is None:
            raise RuntimeError("Unable to register skipped ingestion.")

        return int(result[0])
