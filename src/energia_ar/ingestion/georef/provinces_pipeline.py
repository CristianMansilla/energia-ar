"""Orchestrate ingestion of the official Georef province catalog."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.ingestion.file_registry import register_source_file
from energia_ar.ingestion.georef.provinces import extract_provinces
from energia_ar.ingestion.georef.provinces_loader import load_provinces
from energia_ar.ingestion.run_manager import (
    complete_ingestion_run,
    fail_ingestion_run,
    has_successful_run,
    skip_ingestion_run,
    start_ingestion_run,
)

SOURCE_CODE = "GEOREF"
PIPELINE_NAME = "georef_provinces"


@dataclass(frozen=True, slots=True)
class ProvinceIngestionResult:
    """Represent the outcome of a Georef province ingestion."""

    file_id: int
    run_id: int
    status: Literal["SUCCESS", "SKIPPED"]
    rows_read: int
    rows_loaded: int
    rows_rejected: int


def ingest_provinces(
    settings: DatabaseSettings,
    file_path: Path,
) -> ProvinceIngestionResult:
    """Extract, validate and load the official province catalog."""

    with create_connection(settings) as connection:
        file_id = register_source_file(
            connection,
            SOURCE_CODE,
            file_path,
        )

        # Serialize updates to the shared province catalog.
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_lock(%s, %s)",
                (2026, 1),
            )

        connection.commit()

        if has_successful_run(
            connection,
            file_id,
            PIPELINE_NAME,
        ):
            run_id = skip_ingestion_run(
                connection,
                file_id,
                PIPELINE_NAME,
            )

            connection.commit()

            return ProvinceIngestionResult(
                file_id=file_id,
                run_id=run_id,
                status="SKIPPED",
                rows_read=0,
                rows_loaded=0,
                rows_rejected=0,
            )

        run_id = start_ingestion_run(
            connection,
            file_id,
            PIPELINE_NAME,
        )

        # Persist execution metadata before loading data.
        connection.commit()

        rows_read = 0
        rows_loaded = 0

        try:
            records = extract_provinces(file_path)

            rows_read = len(records)

            rows_loaded = load_provinces(
                connection,
                records,
            )

            if rows_loaded != rows_read:
                raise ValueError(
                    "The number of loaded provinces does not match the number of extracted records."
                )

            complete_ingestion_run(
                connection,
                run_id,
                rows_read=rows_read,
                rows_loaded=rows_loaded,
                rows_rejected=0,
            )

            connection.commit()

        except Exception as error:
            connection.rollback()

            fail_ingestion_run(
                connection,
                run_id,
                error_message=f"{type(error).__name__}: {error}",
                rows_read=rows_read,
                rows_rejected=0,
            )

            connection.commit()

            raise

        return ProvinceIngestionResult(
            file_id=file_id,
            run_id=run_id,
            status="SUCCESS",
            rows_read=rows_read,
            rows_loaded=rows_loaded,
            rows_rejected=0,
        )
