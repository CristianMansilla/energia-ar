"""Audit and ingest CAMMESA monthly balance independently from hourly demand."""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.ingestion.cammesa.monthly_balance import (
    MonthlyBalanceRecord,
    extract_monthly_balance,
)
from energia_ar.ingestion.cammesa.monthly_balance_loader import load_monthly_balance
from energia_ar.ingestion.file_registry import calculate_sha256, register_source_file
from energia_ar.ingestion.run_manager import (
    complete_ingestion_run,
    fail_ingestion_run,
    has_successful_run,
    skip_ingestion_run,
    start_ingestion_run,
)

SOURCE_CODE = "CAMMESA"
PIPELINE_NAME = "cammesa_monthly_balance"


@dataclass(frozen=True, slots=True)
class MonthlyBalanceIngestionResult:
    """Audited monthly balance source-file ingestion outcome."""

    file_id: int
    run_id: int
    status: Literal["SUCCESS", "SKIPPED"]
    rows_read: int
    rows_loaded: int
    rows_rejected: int


def ingest_monthly_balance(
    settings: DatabaseSettings, file_path: Path
) -> MonthlyBalanceIngestionResult:
    """Register, validate and load one version of the monthly balance workbook."""
    original_hash = calculate_sha256(file_path)
    with create_connection(settings) as connection:
        file_id = register_source_file(connection, SOURCE_CODE, file_path)
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(%s::bigint)", (file_id,))
        connection.commit()

        if has_successful_run(connection, file_id, PIPELINE_NAME):
            run_id = skip_ingestion_run(connection, file_id, PIPELINE_NAME)
            connection.commit()
            return MonthlyBalanceIngestionResult(file_id, run_id, "SKIPPED", 0, 0, 0)

        run_id = start_ingestion_run(connection, file_id, PIPELINE_NAME)
        connection.commit()
        rows_read = 0

        def tracked_records() -> Iterator[MonthlyBalanceRecord]:
            nonlocal rows_read
            for record in extract_monthly_balance(file_path):
                rows_read += 1
                yield record

        try:
            rows_loaded = load_monthly_balance(connection, run_id, tracked_records())
            if rows_loaded == 0:
                raise ValueError("The monthly balance workbook has no observations.")
            if calculate_sha256(file_path) != original_hash:
                raise ValueError("The monthly balance workbook changed during ingestion.")
            complete_ingestion_run(connection, run_id, rows_read, rows_loaded)
            connection.commit()
        except Exception as error:
            connection.rollback()
            fail_ingestion_run(
                connection,
                run_id,
                error_message=f"{type(error).__name__}: {error}",
                rows_read=rows_read,
            )
            connection.commit()
            raise

        return MonthlyBalanceIngestionResult(file_id, run_id, "SUCCESS", rows_read, rows_loaded, 0)
