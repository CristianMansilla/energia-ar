"""Read and validate the CAMMESA monthly energy balance workbook."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

SHEET_NAME = "BALANCE"
HEADER_ROW = 4
UNIT = "GWh"
TOTAL_TOLERANCE = Decimal("0.000001")

# Physical source rows are part of the file contract. A layout change must be reviewed.
SOURCE_ROWS: tuple[tuple[int, str, str, bool], ...] = (
    (5, "DEMANDA", "Distribuidor", False),
    (6, "DEMANDA", "Gran Usuario", False),
    (7, "DEMANDA", "Exportacion", False),
    (8, "DEMANDA", "Bombeo", False),
    (9, "DEMANDA", "Consumos Internos", False),
    (10, "DEMANDA", "Perdidas", False),
    (11, "DEMANDA", "TOTAL DEMANDA", True),
    (12, "OFERTA", "Térmica", False),
    (13, "OFERTA", "Nuclear", False),
    (14, "OFERTA", "Renovable (Ley 27 191)", False),
    (15, "OFERTA", "Hidráulica", False),
    (16, "OFERTA", "Importacion", False),
    (17, "OFERTA", "TOTAL GENERACION", True),
)


class MonthlyBalanceValidationError(ValueError):
    """The monthly balance workbook does not match its validated contract."""


@dataclass(frozen=True, slots=True)
class MonthlyBalanceRecord:
    """One original worksheet cell, with its month and metric."""

    source_row_number: int
    source_column_number: int
    balance_side: str
    metric_name: str
    period_month: date
    value_gwh: Decimal
    is_total: bool
    source_formula: str | None


def _number(value: object, location: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise MonthlyBalanceValidationError(f"Expected a numeric GWh value at {location}.")
    number = Decimal(str(value))
    if not number.is_finite():
        raise MonthlyBalanceValidationError(f"Non-finite GWh value at {location}.")
    return number


def _months(sheet: object) -> list[tuple[int, date]]:
    # openpyxl's worksheet types differ between read-only and normal mode.
    cells = sheet[HEADER_ROW]  # type: ignore[index]
    months: list[tuple[int, date]] = []
    ended = False
    for cell in cells[2:]:
        value = cell.value
        if value is None:
            ended = bool(months)
            continue
        if ended or not isinstance(value, (date, datetime)):
            raise MonthlyBalanceValidationError(f"Invalid month header at {cell.coordinate}.")
        month = value.date() if isinstance(value, datetime) else value
        if month.day != 1:
            raise MonthlyBalanceValidationError(f"Month must start on day 1 at {cell.coordinate}.")
        months.append((cell.column, month))
    if not months:
        raise MonthlyBalanceValidationError("No month columns found in BALANCE.")
    ordered = sorted(month for _, month in months)
    for prior, month in pairwise(ordered):
        if (month.year - prior.year) * 12 + month.month - prior.month != 1:
            raise MonthlyBalanceValidationError("Months must be unique and consecutive.")
    return months


def extract_monthly_balance(file_path: Path) -> Iterator[MonthlyBalanceRecord]:
    """Yield validated components and formula totals without inventing missing values."""
    formulas_book = load_workbook(file_path, read_only=True, data_only=False)
    values_book = load_workbook(file_path, read_only=True, data_only=True)
    try:
        if formulas_book.sheetnames != [SHEET_NAME] or values_book.sheetnames != [SHEET_NAME]:
            raise MonthlyBalanceValidationError("Expected exactly one BALANCE worksheet.")
        sheet = formulas_book[SHEET_NAME]
        values = values_book[SHEET_NAME]
        if sheet["A1"].value != "BALANCE TOTAL PASO MENSUAL":
            raise MonthlyBalanceValidationError("Unexpected workbook title in A1.")
        if sheet["A2"].value != f"Unidad: {UNIT}":
            raise MonthlyBalanceValidationError("Expected the workbook unit to be GWh in A2.")
        if (sheet["A4"].value, sheet["B4"].value) != ("BALANCE", "TIPO"):
            raise MonthlyBalanceValidationError("Unexpected BALANCE/TIPO headers in row 4.")

        for row_number, side, metric, _ in SOURCE_ROWS:
            if sheet.cell(row_number, 2).value != metric:
                raise MonthlyBalanceValidationError(f"Unexpected metric in B{row_number}.")
            expected_side = side if row_number in (5, 12) else None
            if sheet.cell(row_number, 1).value != expected_side:
                raise MonthlyBalanceValidationError(f"Unexpected section in A{row_number}.")

        for row_number, row in enumerate(sheet.iter_rows(min_row=18, values_only=True), start=18):
            if any(value is not None for value in row):
                raise MonthlyBalanceValidationError(
                    f"Unexpected source content after the known metrics at row {row_number}."
                )

        for column, period in _months(sheet):
            records: list[MonthlyBalanceRecord] = []
            component_sums = {"DEMANDA": Decimal(0), "OFERTA": Decimal(0)}
            total_values: dict[str, Decimal] = {}
            for row_number, side, metric, is_total in SOURCE_ROWS:
                cell = sheet.cell(row_number, column)
                cached = values.cell(row_number, column)
                address = f"{get_column_letter(column)}{row_number}"
                if is_total:
                    first_row, last_row = (5, 10) if side == "DEMANDA" else (12, 16)
                    letter = get_column_letter(column)
                    expected_formula = f"=SUM({letter}{first_row}:{letter}{last_row})"
                    if cell.value != expected_formula:
                        raise MonthlyBalanceValidationError(
                            f"Unexpected total formula at {address}."
                        )
                    amount = _number(cached.value, address)
                    total_values[side] = amount
                    formula = str(cell.value)
                else:
                    amount = _number(cell.value, address)
                    component_sums[side] += amount
                    formula = None
                records.append(
                    MonthlyBalanceRecord(
                        source_row_number=row_number,
                        source_column_number=column,
                        balance_side=side,
                        metric_name=metric,
                        period_month=period,
                        value_gwh=amount,
                        is_total=is_total,
                        source_formula=formula,
                    )
                )

            for side in ("DEMANDA", "OFERTA"):
                if abs(component_sums[side] - total_values[side]) > TOTAL_TOLERANCE:
                    raise MonthlyBalanceValidationError(
                        f"{side} components do not match the source total for {period}."
                    )
            if abs(component_sums["DEMANDA"] - component_sums["OFERTA"]) > TOTAL_TOLERANCE:
                raise MonthlyBalanceValidationError(
                    f"Demand and supply do not balance for {period}."
                )
            yield from records
    finally:
        formulas_book.close()
        values_book.close()
