"""Run the independent CAMMESA monthly balance flow through Core."""

import logging
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from energia_ar.config import DatabaseSettings
from energia_ar.database import check_connection, create_connection
from energia_ar.ingestion.cammesa.monthly_balance_pipeline import (
    MonthlyBalanceIngestionResult,
    ingest_monthly_balance,
)
from energia_ar.transformations.monthly_balance import (
    MonthlyBalanceTransformationResult,
    transform_monthly_balance,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class MonthlyBalancePipelineResult:
    """Combined ingestion and Core result with elapsed time."""

    ingestion: MonthlyBalanceIngestionResult
    core: MonthlyBalanceTransformationResult
    elapsed_seconds: float


def run_monthly_balance_pipeline(
    settings: DatabaseSettings, file_path: Path
) -> MonthlyBalancePipelineResult:
    """Validate prerequisites, ingest the file and update Core."""
    started = perf_counter()
    if not file_path.is_file():
        raise FileNotFoundError(f"Required source file not found: {file_path}")
    if not check_connection(settings):
        raise ConnectionError("PostgreSQL connectivity check failed.")

    logger.info("Stage 1/2: CAMMESA monthly balance ingestion")
    ingestion = ingest_monthly_balance(settings, file_path)
    logger.info(
        "Monthly balance ingestion completed: status=%s run_id=%s rows_loaded=%s",
        ingestion.status,
        ingestion.run_id,
        ingestion.rows_loaded,
    )
    logger.info("Stage 2/2: Monthly balance normalization to Core")
    with create_connection(settings) as connection:
        core = transform_monthly_balance(connection)
    elapsed = perf_counter() - started
    logger.info(
        "Monthly balance Core completed: selected=%s affected=%s unchanged=%s in %.2fs",
        core.selected_records,
        core.rows_affected,
        core.rows_unchanged,
        elapsed,
    )
    return MonthlyBalancePipelineResult(ingestion, core, elapsed)
