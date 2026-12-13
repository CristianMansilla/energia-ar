"""Command-line entry point for the EnergiaAR pipeline."""

import argparse
import logging
from pathlib import Path

from energia_ar.config import DatabaseSettings
from energia_ar.orchestration.pipeline import run_pipeline

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_GEOREF_FILE = PROJECT_ROOT / "data" / "bronze" / "georef" / "json" / "provincias.json"

DEFAULT_CAMMESA_FILE = (
    PROJECT_ROOT / "data" / "bronze" / "cammesa" / "excel" / "Demanda Horaria por Provincia.xlsx"
)

logger = logging.getLogger(__name__)


def main() -> int:
    """Run the pipeline and return a process exit code."""

    parser = argparse.ArgumentParser(
        description="Execute the EnergiaAR ingestion and core pipeline.",
    )

    parser.add_argument(
        "--georef-file",
        type=Path,
        default=DEFAULT_GEOREF_FILE,
        help="Path to the Georef province JSON file.",
    )

    parser.add_argument(
        "--cammesa-file",
        type=Path,
        default=DEFAULT_CAMMESA_FILE,
        help="Path to the CAMMESA hourly demand workbook.",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    try:
        settings = DatabaseSettings.from_env()

        result = run_pipeline(
            settings=settings,
            georef_file=args.georef_file,
            cammesa_file=args.cammesa_file,
        )

    except Exception:
        logger.exception("EnergiaAR pipeline failed.")
        return 1

    print()
    print("=" * 60)
    print("ENERGIAAR - CORE PIPELINE SUMMARY")
    print("=" * 60)
    print(f"Georef status:         {result.georef.status}")
    print(f"Georef run ID:         {result.georef.run_id}")
    print(f"Georef rows loaded:    {result.georef.rows_loaded:,}")
    print(f"CAMMESA status:        {result.cammesa.status}")
    print(f"CAMMESA run ID:        {result.cammesa.run_id}")
    print(f"CAMMESA rows loaded:   {result.cammesa.rows_loaded:,}")
    print(f"Aliases affected:     {result.aliases_affected:,}")
    print(f"Core source records:  {result.core.source_records:,}")
    print(f"Core selected:        {result.core.selected_records:,}")
    print(f"Core affected:        {result.core.rows_affected:,}")
    print(f"Core unchanged:       {result.core.rows_unchanged:,}")
    print(f"Execution time:       {result.elapsed_seconds:.2f} seconds")
    print("=" * 60)
    print("PIPELINE COMPLETED SUCCESSFULLY")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
