"""Unit tests for CAMMESA hourly demand extraction."""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import Workbook

from energia_ar.ingestion.cammesa.hourly_demand import (
    EXPECTED_HEADERS,
    PROVINCE_NAMES,
    SHEET_NAME,
    HourlyDemandValidationError,
    extract_hourly_demand,
    parse_demand,
    parse_reporting_date,
    parse_reporting_hour,
    validate_headers,
)

pytestmark = pytest.mark.unit


def build_valid_row() -> list[object]:
    """Create a valid synthetic CAMMESA source row."""
    return [
        2023,
        "ENERO",
        1,
        1,
        "FERIADO",
        "DOMINGO",
        datetime(2023, 1, 1),
        1,
        *([10] * 22),
        220,
    ]


def create_workbook(
    file_path: Path,
    rows: list[list[object]],
    headers: tuple[object, ...] = EXPECTED_HEADERS,
    sheet_name: str = SHEET_NAME,
) -> Path:
    """Create a temporary CAMMESA-compatible workbook."""
    workbook = Workbook()
    sheet = workbook.active

    assert sheet is not None

    sheet.title = sheet_name

    for _ in range(3):
        sheet.append([])

    sheet.append(list(headers))

    for row in rows:
        sheet.append(row)

    workbook.save(file_path)
    workbook.close()

    return file_path


def test_validate_expected_headers() -> None:
    """Accept the original CAMMESA headers."""
    validate_headers(EXPECTED_HEADERS)


def test_validate_headers_with_empty_extra_column() -> None:
    """Accept an unnamed trailing column."""
    validate_headers((*EXPECTED_HEADERS, None))


def test_reject_unexpected_headers() -> None:
    """Reject an invalid worksheet structure."""
    with pytest.raises(HourlyDemandValidationError):
        validate_headers(("INVALID",))


def test_reject_additional_named_column() -> None:
    """Reject unexpected named columns."""
    with pytest.raises(HourlyDemandValidationError):
        validate_headers((*EXPECTED_HEADERS, "UNKNOWN"))


def test_parse_datetime() -> None:
    """Convert an Excel datetime into a reporting date."""
    assert parse_reporting_date(
        datetime(2023, 1, 1),
        5,
    ) == date(2023, 1, 1)


def test_parse_date() -> None:
    """Accept a Python date."""
    assert parse_reporting_date(
        date(2023, 1, 1),
        5,
    ) == date(2023, 1, 1)


@pytest.mark.parametrize("value", [None, "", "2023-01-01", 123])
def test_reject_invalid_reporting_date(value: object) -> None:
    """Reject invalid reporting dates."""
    with pytest.raises(HourlyDemandValidationError):
        parse_reporting_date(value, 5)


@pytest.mark.parametrize("hour", [1, 12, 24])
def test_parse_valid_reporting_hour(hour: int) -> None:
    """Accept hours within the CAMMESA convention."""
    assert parse_reporting_hour(hour, 5) == hour


@pytest.mark.parametrize(
    "hour",
    [0, 25, -1, None, "12", 12.5, True],
)
def test_reject_invalid_reporting_hour(hour: object) -> None:
    """Reject invalid reporting hours."""
    with pytest.raises(HourlyDemandValidationError):
        parse_reporting_hour(hour, 5)


@pytest.mark.parametrize(
    "value",
    [0, 10, 10.5, Decimal("10.125")],
)
def test_parse_valid_demand(
    value: int | float | Decimal,
) -> None:
    """Convert valid numeric demand into Decimal."""
    assert parse_demand(
        value,
        5,
        "CORRIENTES",
    ) == Decimal(str(value))


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "10.5",
        True,
        -1,
        float("inf"),
        float("-inf"),
        float("nan"),
        Decimal("NaN"),
    ],
)
def test_reject_invalid_demand(value: object) -> None:
    """Reject missing, negative and non-finite demand."""
    with pytest.raises(HourlyDemandValidationError):
        parse_demand(value, 5, "CORRIENTES")


def test_extract_valid_workbook(tmp_path: Path) -> None:
    """Transform one source row into 22 provincial observations."""
    file_path = create_workbook(
        tmp_path / "valid.xlsx",
        [build_valid_row()],
    )

    records = list(extract_hourly_demand(file_path))

    assert len(records) == 22
    assert records[0].source_row_number == 5
    assert records[0].reporting_date == date(2023, 1, 1)
    assert records[0].reporting_hour == 1
    assert records[0].province_name == "BUENOS AIRES"
    assert records[0].demand_mwh == Decimal("10")

    assert tuple(record.province_name for record in records) == PROVINCE_NAMES

    assert sum(record.demand_mwh for record in records) == Decimal("220")


def test_extract_multiple_hours(tmp_path: Path) -> None:
    """Transform multiple hourly source rows."""
    first_row = build_valid_row()
    second_row = build_valid_row()
    second_row[7] = 2

    file_path = create_workbook(
        tmp_path / "multiple_hours.xlsx",
        [first_row, second_row],
    )

    records = list(extract_hourly_demand(file_path))

    assert len(records) == 44
    assert records[0].reporting_hour == 1
    assert records[22].reporting_hour == 2
    assert records[22].source_row_number == 6


def test_reject_missing_worksheet(tmp_path: Path) -> None:
    """Reject a workbook without the required worksheet."""
    file_path = create_workbook(
        tmp_path / "missing_sheet.xlsx",
        [build_valid_row()],
        sheet_name="INVALID",
    )

    with pytest.raises(
        HourlyDemandValidationError,
        match="Required worksheet not found",
    ):
        list(extract_hourly_demand(file_path))


def test_reject_duplicate_hour(tmp_path: Path) -> None:
    """Reject duplicate reporting date and hour combinations."""
    file_path = create_workbook(
        tmp_path / "duplicate.xlsx",
        [build_valid_row(), build_valid_row()],
    )

    with pytest.raises(
        HourlyDemandValidationError,
        match="duplicate date/hour key",
    ):
        list(extract_hourly_demand(file_path))


def test_reject_inconsistent_total(tmp_path: Path) -> None:
    """Reject provincial demand that does not match the total."""
    row = build_valid_row()
    row[30] = 999

    file_path = create_workbook(
        tmp_path / "invalid_total.xlsx",
        [row],
    )

    with pytest.raises(
        HourlyDemandValidationError,
        match="does not match the reported total",
    ):
        list(extract_hourly_demand(file_path))


def test_reject_unexpected_extra_value(tmp_path: Path) -> None:
    """Reject values in unexpected trailing columns."""
    row = build_valid_row()
    row.append(123)

    file_path = create_workbook(
        tmp_path / "extra_value.xlsx",
        [row],
    )

    with pytest.raises(
        HourlyDemandValidationError,
        match="unexpected additional values",
    ):
        list(extract_hourly_demand(file_path))


def test_skip_empty_rows(tmp_path: Path) -> None:
    """Ignore empty worksheet rows."""
    file_path = create_workbook(
        tmp_path / "empty_rows.xlsx",
        [[], build_valid_row()],
    )

    records = list(extract_hourly_demand(file_path))

    assert len(records) == 22
    assert records[0].source_row_number == 6


def test_accept_total_within_tolerance(tmp_path: Path) -> None:
    """Accept minor numeric differences within the tolerance."""
    row = build_valid_row()
    row[30] = 220.005

    file_path = create_workbook(
        tmp_path / "valid_tolerance.xlsx",
        [row],
    )

    records = list(extract_hourly_demand(file_path))

    assert len(records) == 22


def test_reject_invalid_demand_in_workbook(tmp_path: Path) -> None:
    """Reject a workbook containing a negative demand value."""
    row = build_valid_row()
    row[8] = -10

    file_path = create_workbook(
        tmp_path / "negative_demand.xlsx",
        [row],
    )

    with pytest.raises(
        HourlyDemandValidationError,
        match="invalid demand value",
    ):
        list(extract_hourly_demand(file_path))
