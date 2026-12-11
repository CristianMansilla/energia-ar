"""Extract and validate CAMMESA hourly electricity demand."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook

SHEET_NAME = "Demanda por Provincia"
HEADER_ROW = 4

EXPECTED_HEADERS = (
    "AÑO",
    "MES",
    "N° MES",
    "N° DIA",
    "TIPO DIA",
    "DIA",
    "FECHA",
    "HORA",
    "BUENOS AIRES",
    "CATAMARCA",
    "CHACO",
    "CHUBUT",
    "CORDOBA",
    "CORRIENTES",
    "ENTRE RIOS",
    "FORMOSA",
    "JUJUY",
    "LA PAMPA",
    "LA RIOJA",
    "MENDOZA",
    "MISIONES",
    "NEUQUEN",
    "RIO NEGRO",
    "SALTA",
    "SAN JUAN",
    "SAN LUIS",
    "SANTA CRUZ",
    "SANTA FE",
    "SGO.DEL ESTERO",
    "TUCUMAN",
    "TOTAL",
)

PROVINCE_NAMES = EXPECTED_HEADERS[8:30]
TOTAL_TOLERANCE = Decimal("0.01")


class HourlyDemandValidationError(ValueError):
    """Raised when a source record violates the expected data contract."""


@dataclass(frozen=True, slots=True)
class HourlyDemandRecord:
    """Represent a validated provincial hourly demand observation."""

    source_row_number: int
    reporting_date: date
    reporting_hour: int
    province_name: str
    demand_mwh: Decimal


def validate_headers(headers: tuple[object, ...]) -> None:
    """Validate the expected worksheet structure."""
    if headers[: len(EXPECTED_HEADERS)] != EXPECTED_HEADERS:
        raise HourlyDemandValidationError("Unexpected CAMMESA hourly demand headers.")

    if any(header is not None for header in headers[len(EXPECTED_HEADERS) :]):
        raise HourlyDemandValidationError("Unexpected additional named columns.")


def parse_reporting_date(
    value: object,
    row_number: int,
) -> date:
    """Convert an Excel reporting date into a Python date."""
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    raise HourlyDemandValidationError(f"Row {row_number}: invalid reporting date: {value!r}")


def parse_reporting_hour(
    value: object,
    row_number: int,
) -> int:
    """Validate the original CAMMESA hour convention."""
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 24:
        raise HourlyDemandValidationError(f"Row {row_number}: invalid reporting hour: {value!r}")

    return value


def parse_demand(
    value: object,
    row_number: int,
    column_name: str,
) -> Decimal:
    """Validate and convert an electricity demand measurement."""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise HourlyDemandValidationError(
            f"Row {row_number}, {column_name}: invalid demand value: {value!r}"
        )

    demand = Decimal(str(value))

    if not demand.is_finite() or demand < 0:
        raise HourlyDemandValidationError(
            f"Row {row_number}, {column_name}: invalid demand value: {value!r}"
        )

    return demand


def extract_hourly_demand(
    file_path: Path,
) -> Iterator[HourlyDemandRecord]:
    """Stream validated hourly demand records from a CAMMESA workbook."""
    workbook = load_workbook(
        file_path,
        read_only=True,
        data_only=True,
    )

    try:
        if SHEET_NAME not in workbook.sheetnames:
            raise HourlyDemandValidationError(f"Required worksheet not found: {SHEET_NAME}")

        sheet = workbook[SHEET_NAME]

        headers = next(
            sheet.iter_rows(
                min_row=HEADER_ROW,
                max_row=HEADER_ROW,
                values_only=True,
            ),
            (),
        )

        validate_headers(headers)

        seen_keys: set[tuple[date, int]] = set()

        for row_number, row in enumerate(
            sheet.iter_rows(
                min_row=HEADER_ROW + 1,
                values_only=True,
            ),
            start=HEADER_ROW + 1,
        ):
            if all(value is None for value in row):
                continue

            if len(row) < len(EXPECTED_HEADERS):
                raise HourlyDemandValidationError(f"Row {row_number}: incomplete source row.")

            if any(value is not None for value in row[len(EXPECTED_HEADERS) :]):
                raise HourlyDemandValidationError(
                    f"Row {row_number}: unexpected additional values."
                )

            reporting_date = parse_reporting_date(
                row[6],
                row_number,
            )

            reporting_hour = parse_reporting_hour(
                row[7],
                row_number,
            )

            key = (reporting_date, reporting_hour)

            if key in seen_keys:
                raise HourlyDemandValidationError(
                    f"Row {row_number}: duplicate date/hour key: {key}"
                )

            seen_keys.add(key)

            records = [
                HourlyDemandRecord(
                    source_row_number=row_number,
                    reporting_date=reporting_date,
                    reporting_hour=reporting_hour,
                    province_name=province_name,
                    demand_mwh=parse_demand(
                        row[index],
                        row_number,
                        province_name,
                    ),
                )
                for index, province_name in enumerate(
                    PROVINCE_NAMES,
                    start=8,
                )
            ]

            reported_total = parse_demand(
                row[30],
                row_number,
                "TOTAL",
            )

            calculated_total = sum(
                (record.demand_mwh for record in records),
                Decimal("0"),
            )

            if abs(calculated_total - reported_total) > TOTAL_TOLERANCE:
                raise HourlyDemandValidationError(
                    f"Row {row_number}: provincial demand does not match the reported total."
                )

            yield from records

    finally:
        workbook.close()
