"""Orchestrate CAMMESA hourly demand ingestion."""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.ingestion.cammesa.hourly_demand import (
    HourlyDemandRecord,
    extract_hourly_demand,
)
from energia_ar.ingestion.cammesa.hourly_demand_loader import (
    load_hourly_demand,
)
from energia_ar.ingestion.file_registry import register_source_file
from energia_ar.ingestion.run_manager import (
    complete_ingestion_run,
    fail_ingestion_run,
    has_successful_run,
    skip_ingestion_run,
    start_ingestion_run,
)

SOURCE_CODE = "CAMMESA"
PIPELINE_NAME = "cammesa_hourly_demand"


@dataclass(frozen=True, slots=True)
class HourlyDemandIngestionResult:
    """Represent the outcome of an hourly demand ingestion."""

    file_id: int
    run_id: int
    status: Literal["SUCCESS", "SKIPPED"]
    rows_read: int
    rows_loaded: int
    rows_rejected: int


def ingest_hourly_demand(
    settings: DatabaseSettings,
    file_path: Path,
) -> HourlyDemandIngestionResult:
    """Extract, validate and load CAMMESA hourly demand."""

    with create_connection(settings) as connection:
        file_id = register_source_file(
            connection,
            SOURCE_CODE,
            file_path,
        )

        # Serialize ingestion of the same registered file.
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_lock(%s::bigint)",
                (file_id,),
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

            return HourlyDemandIngestionResult(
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

        def tracked_records() -> Iterator[HourlyDemandRecord]:
            """Track validated records emitted by the extractor."""
            nonlocal rows_read

            for record in extract_hourly_demand(file_path):
                rows_read += 1
                yield record

        try:
            rows_loaded = load_hourly_demand(
                connection,
                run_id,
                tracked_records(),
            )

            if rows_loaded == 0:
                raise ValueError("The source workbook contains no demand records.")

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

        return HourlyDemandIngestionResult(
            file_id=file_id,
            run_id=run_id,
            status="SUCCESS",
            rows_read=rows_read,
            rows_loaded=rows_loaded,
            rows_rejected=0,
        )
