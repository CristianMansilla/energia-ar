"""Run the standalone CAMMESA monthly balance pipeline through Core."""

import argparse
import logging
from pathlib import Path

from energia_ar.config import DatabaseSettings
from energia_ar.orchestration.monthly_balance import run_monthly_balance_pipeline

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FILE = PROJECT_ROOT / "data/bronze/cammesa/excel/Balance Mensual.xlsx"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_FILE,
        help="Path to the original Balance Mensual.xlsx workbook.",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    try:
        result = run_monthly_balance_pipeline(DatabaseSettings.from_env(), args.file)
    except Exception:
        logging.exception("CAMMESA monthly balance pipeline failed")
        return 1
    logging.info(
        "Monthly balance completed: status=%s staging=%s core_affected=%s elapsed=%.2fs",
        result.ingestion.status,
        result.ingestion.rows_loaded,
        result.core.rows_affected,
        result.elapsed_seconds,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
