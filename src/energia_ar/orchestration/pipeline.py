"""Coordinate the EnergiaAR ingestion and core transformation pipeline."""

import logging
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from energia_ar.config import DatabaseSettings
from energia_ar.database import check_connection, create_connection
from energia_ar.ingestion.cammesa.hourly_demand_pipeline import (
    HourlyDemandIngestionResult,
    ingest_hourly_demand,
)
from energia_ar.ingestion.georef.provinces_pipeline import (
    ProvinceIngestionResult,
    ingest_provinces,
)
from energia_ar.transformations.hourly_demand import (
    HourlyDemandTransformationResult,
    transform_hourly_demand,
)
from energia_ar.transformations.province_aliases import (
    load_cammesa_province_aliases,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PipelineResult:
    """Represent the outcome of the complete core pipeline."""

    georef: ProvinceIngestionResult
    cammesa: HourlyDemandIngestionResult
    aliases_affected: int
    core: HourlyDemandTransformationResult
    elapsed_seconds: float


def run_pipeline(
    settings: DatabaseSettings,
    georef_file: Path,
    cammesa_file: Path,
) -> PipelineResult:
    """Execute ingestion and core transformation in dependency order."""

    started_at = perf_counter()

    logger.info("Starting EnergiaAR pipeline.")

    # Validate both source files before changing database state.
    for file_path in (georef_file, cammesa_file):
        if not file_path.is_file():
            raise FileNotFoundError(f"Required source file not found: {file_path}")

    logger.info("Checking PostgreSQL connectivity.")

    if not check_connection(settings):
        raise ConnectionError("PostgreSQL connectivity check failed.")

    # Stage 1: Geographic reference catalog.
    logger.info("Stage 1/4: Georef province ingestion.")

    georef_result = ingest_provinces(
        settings,
        georef_file,
    )

    logger.info(
        "Georef completed: status=%s, run_id=%s, rows_loaded=%s",
        georef_result.status,
        georef_result.run_id,
        georef_result.rows_loaded,
    )

    # Stage 2: CAMMESA hourly electricity demand.
    logger.info("Stage 2/4: CAMMESA hourly demand ingestion.")

    cammesa_result = ingest_hourly_demand(
        settings,
        cammesa_file,
    )

    logger.info(
        "CAMMESA completed: status=%s, run_id=%s, rows_loaded=%s",
        cammesa_result.status,
        cammesa_result.run_id,
        cammesa_result.rows_loaded,
    )

    # Stages 3 and 4 share a transaction.
    with create_connection(settings) as connection:
        logger.info("Stage 3/4: Loading geographic aliases.")

        aliases_affected = load_cammesa_province_aliases(
            connection,
        )

        logger.info(
            "Geographic aliases affected: %s",
            aliases_affected,
        )

        logger.info("Stage 4/4: Transforming hourly demand into Core.")

        core_result = transform_hourly_demand(
            connection,
        )

        logger.info(
            "Core transformation completed: selected=%s, affected=%s, unchanged=%s",
            core_result.selected_records,
            core_result.rows_affected,
            core_result.rows_unchanged,
        )

    elapsed_seconds = perf_counter() - started_at

    logger.info(
        "EnergiaAR core pipeline completed in %.2f seconds.",
        elapsed_seconds,
    )

    return PipelineResult(
        georef=georef_result,
        cammesa=cammesa_result,
        aliases_affected=aliases_affected,
        core=core_result,
        elapsed_seconds=elapsed_seconds,
    )
