"""Reproduce a compact structural and quality profile of CAMMESA Balance Mensual."""

import argparse
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook

from energia_ar.ingestion.cammesa.monthly_balance import (
    SOURCE_ROWS,
    extract_monthly_balance,
)
from energia_ar.ingestion.file_registry import calculate_sha256

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FILE = PROJECT_ROOT / "data/bronze/cammesa/excel/Balance Mensual.xlsx"


def profile(file_path: Path) -> dict[str, object]:
    """Return a JSON-ready workbook inventory and validated observation counts."""
    workbook = load_workbook(file_path, read_only=False, data_only=False)
    try:
        sheet = workbook.active
        assert sheet is not None
        formulas = sum(cell.data_type == "f" for row in sheet for cell in row)
        merged = [str(item) for item in sheet.merged_cells.ranges]
        dimensions = {"rows": sheet.max_row, "columns": sheet.max_column}
    finally:
        workbook.close()

    records = list(extract_monthly_balance(file_path))
    months = sorted({record.period_month for record in records})
    by_metric = Counter(f"{r.balance_side}/{r.metric_name}" for r in records)
    by_side = Counter(r.balance_side for r in records)
    values = [r.value_gwh for r in records if not r.is_total]
    return {
        "file": file_path.name,
        "size_bytes": file_path.stat().st_size,
        "sha256": calculate_sha256(file_path),
        "sheet": "BALANCE",
        "worksheet_dimensions_including_formatting": dimensions,
        "merged_ranges": merged,
        "formula_cells": formulas,
        "unit": "GWh",
        "first_month": months[0].isoformat(),
        "last_month": months[-1].isoformat(),
        "months": len(months),
        "source_metric_rows": len(SOURCE_ROWS),
        "source_cells": len(records),
        "components": sum(not r.is_total for r in records),
        "formula_totals": sum(r.is_total for r in records),
        "negative_components": sum(value < Decimal(0) for value in values),
        "zero_components": sum(value == Decimal(0) for value in values),
        "null_source_cells": 0,
        "side_counts": dict(by_side),
        "metric_counts": dict(by_metric),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    args = parser.parse_args()
    print(json.dumps(profile(args.file), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
