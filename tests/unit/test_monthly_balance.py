"""Unit tests for the monthly balance workbook contract."""

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from openpyxl import Workbook, load_workbook

from energia_ar.ingestion.cammesa.monthly_balance import (
    SOURCE_ROWS,
    MonthlyBalanceValidationError,
    extract_monthly_balance,
)

MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def create_balance_file(path: Path) -> None:
    """Create a two-month workbook with formula caches, including a valid negative."""
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.title = "BALANCE"
    sheet["A1"] = "BALANCE TOTAL PASO MENSUAL"
    sheet["A2"] = "Unidad: GWh"
    sheet["A4"] = "BALANCE"
    sheet["B4"] = "TIPO"
    sheet["C4"] = datetime(2023, 1, 1)
    sheet["D4"] = datetime(2023, 2, 1)
    for row, side, metric, is_total in SOURCE_ROWS:
        sheet.cell(row, 2, metric)
        if row in (5, 12):
            sheet.cell(row, 1, side)
        for column, letter in ((3, "C"), (4, "D")):
            if is_total:
                start, end = (5, 10) if side == "DEMANDA" else (12, 16)
                sheet.cell(row, column, f"=SUM({letter}{start}:{letter}{end})")
            elif column == 3 and row == 7:
                sheet.cell(row, column, -1)
            elif (column == 3 and row == 5) or (column == 4 and row == 12):
                sheet.cell(row, column, 2)
            else:
                sheet.cell(row, column, 1)
    workbook.save(path)
    workbook.close()
    set_formula_cache(path, {"C11": "5", "C17": "5", "D11": "6", "D17": "6"})


def set_formula_cache(path: Path, cached_values: dict[str, str]) -> None:
    """Populate source-formula caches as Excel does when saving a calculated file."""
    with ZipFile(path) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    root = ElementTree.fromstring(files["xl/worksheets/sheet1.xml"])
    for cell in root.findall(f".//{{{MAIN_NS}}}c"):
        address = cell.attrib.get("r")
        if address in cached_values:
            value = cell.find(f"{{{MAIN_NS}}}v")
            assert value is not None
            value.text = cached_values[address]
    ElementTree.register_namespace("", MAIN_NS)
    files["xl/worksheets/sheet1.xml"] = ElementTree.tostring(root, encoding="utf-8")
    with ZipFile(path, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)


@pytest.mark.unit
def test_extracts_components_and_totals_with_source_coordinates(tmp_path: Path) -> None:
    path = tmp_path / "balance.xlsx"
    create_balance_file(path)
    records = list(extract_monthly_balance(path))
    assert len(records) == 26
    assert sum(record.is_total for record in records) == 4
    assert records[2].value_gwh == Decimal("-1")
    assert records[6].source_formula == "=SUM(C5:C10)"
    assert records[6].source_row_number == 11
    assert records[6].source_column_number == 3
    assert records[-1].period_month.isoformat() == "2023-02-01"


@pytest.mark.unit
def test_rejects_missing_value_instead_of_treating_it_as_zero(tmp_path: Path) -> None:
    path = tmp_path / "balance.xlsx"
    create_balance_file(path)
    workbook = load_workbook(path)
    sheet = workbook.active
    assert sheet is not None
    sheet["C7"] = None
    workbook.save(path)
    workbook.close()
    with pytest.raises(MonthlyBalanceValidationError, match="numeric GWh value at C7"):
        list(extract_monthly_balance(path))


@pytest.mark.unit
def test_rejects_stale_total_cache(tmp_path: Path) -> None:
    path = tmp_path / "balance.xlsx"
    create_balance_file(path)
    set_formula_cache(path, {"C11": "999"})
    with pytest.raises(MonthlyBalanceValidationError, match="DEMANDA components"):
        list(extract_monthly_balance(path))


@pytest.mark.unit
def test_rejects_nonconsecutive_months(tmp_path: Path) -> None:
    path = tmp_path / "balance.xlsx"
    create_balance_file(path)
    workbook = load_workbook(path)
    sheet = workbook.active
    assert sheet is not None
    sheet["D4"] = datetime(2023, 4, 1)
    workbook.save(path)
    workbook.close()
    with pytest.raises(MonthlyBalanceValidationError, match="unique and consecutive"):
        list(extract_monthly_balance(path))


@pytest.mark.unit
def test_reordered_month_columns_keep_their_header_period(tmp_path: Path) -> None:
    path = tmp_path / "balance.xlsx"
    create_balance_file(path)
    workbook = load_workbook(path)
    sheet = workbook.active
    assert sheet is not None
    sheet["C4"] = datetime(2023, 2, 1)
    sheet["D4"] = datetime(2023, 1, 1)
    workbook.save(path)
    workbook.close()
    set_formula_cache(path, {"C11": "5", "C17": "5", "D11": "6", "D17": "6"})
    records = list(extract_monthly_balance(path))
    assert records[0].period_month.isoformat() == "2023-02-01"
    assert records[13].period_month.isoformat() == "2023-01-01"


@pytest.mark.unit
def test_duplicate_month_headers_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "balance.xlsx"
    create_balance_file(path)
    workbook = load_workbook(path)
    sheet = workbook.active
    assert sheet is not None
    sheet["D4"] = datetime(2023, 1, 1)
    workbook.save(path)
    workbook.close()
    with pytest.raises(MonthlyBalanceValidationError, match="unique and consecutive"):
        list(extract_monthly_balance(path))


@pytest.mark.unit
def test_appended_month_is_extracted_without_fixed_period_count(tmp_path: Path) -> None:
    path = tmp_path / "balance.xlsx"
    create_balance_file(path)
    workbook = load_workbook(path)
    sheet = workbook.active
    assert sheet is not None
    sheet["E4"] = datetime(2023, 3, 1)
    for row, _side, _metric, is_total in SOURCE_ROWS:
        if is_total:
            first, last = (5, 10) if row == 11 else (12, 16)
            sheet[f"E{row}"] = f"=SUM(E{first}:E{last})"
        else:
            sheet[f"E{row}"] = 2 if row == 12 else 1
    workbook.save(path)
    workbook.close()
    set_formula_cache(
        path,
        {"C11": "5", "C17": "5", "D11": "6", "D17": "6", "E11": "6", "E17": "6"},
    )
    records = list(extract_monthly_balance(path))
    assert len(records) == 39
    assert records[-1].period_month.isoformat() == "2023-03-01"


@pytest.mark.unit
@pytest.mark.parametrize(
    ("address", "value", "message"),
    [
        ("A2", "Unidad: MWh", "unit to be GWh"),
        ("B5", "Otro concepto", "Unexpected metric"),
        ("C4", "enero", "Invalid month header"),
        ("C11", "=SUM(C5:C9)", "Unexpected total formula"),
        ("B18", "Nuevo concepto", "Unexpected source content"),
    ],
)
def test_rejects_unreviewed_source_structure(
    tmp_path: Path, address: str, value: str, message: str
) -> None:
    path = tmp_path / "balance.xlsx"
    create_balance_file(path)
    workbook = load_workbook(path)
    sheet = workbook.active
    assert sheet is not None
    sheet[address] = value
    workbook.save(path)
    workbook.close()
    with pytest.raises(MonthlyBalanceValidationError, match=message):
        list(extract_monthly_balance(path))


@pytest.mark.unit
def test_rejects_demand_supply_imbalance_even_when_totals_match(tmp_path: Path) -> None:
    path = tmp_path / "balance.xlsx"
    create_balance_file(path)
    workbook = load_workbook(path)
    sheet = workbook.active
    assert sheet is not None
    sheet["C5"] = 3
    workbook.save(path)
    workbook.close()
    set_formula_cache(path, {"C11": "6", "C17": "5", "D11": "6", "D17": "6"})
    with pytest.raises(MonthlyBalanceValidationError, match="do not balance"):
        list(extract_monthly_balance(path))
