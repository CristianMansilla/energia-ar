"""Profile CAMMESA hourly electricity demand by province."""

from collections import Counter
from datetime import datetime
from math import isclose
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

SOURCE_FILE = Path("data/bronze/cammesa/excel/Demanda Horaria por Provincia.xlsx")

HEADER_ROW = 4


def main() -> None:
    workbook = load_workbook(
        SOURCE_FILE,
        read_only=True,
        data_only=True,
    )

    try:
        sheet = workbook["Demanda por Provincia"]

        headers = next(
            sheet.iter_rows(
                min_row=HEADER_ROW,
                max_row=HEADER_ROW,
                values_only=True,
            )
        )

        print("=== DATASET PROFILE ===")
        print(f"File: {SOURCE_FILE.name}")
        print(f"Sheet: {sheet.title}")
        print(f"Declared rows: {sheet.max_row}")
        print(f"Declared columns: {sheet.max_column}")

        print("\n=== HEADERS ===")

        for index, header in enumerate(headers, start=1):
            print(f"{index}: {header!r}")

        dates: list[datetime] = []
        hours: Counter[int] = Counter()
        keys: Counter[tuple[datetime, int]] = Counter()

        empty_rows = 0
        invalid_rows = 0
        valid_rows = 0

        totals_checked = 0
        totals_matched = 0
        totals_mismatched = 0
        totals_skipped = 0
        max_difference = 0.0

        missing_values: Counter[str] = Counter()
        non_numeric_values: Counter[str] = Counter()
        negative_values: Counter[str] = Counter()

        unnamed_columns = {
            index: get_column_letter(index + 1)
            for index, header in enumerate(headers)
            if header is None
        }

        unnamed_non_empty_values: Counter[str] = Counter()

        for row in sheet.iter_rows(
            min_row=HEADER_ROW + 1,
            values_only=True,
        ):
            for index, column_letter in unnamed_columns.items():
                if row[index] is not None:
                    unnamed_non_empty_values[column_letter] += 1

            if all(value is None for value in row):
                empty_rows += 1
                continue

            date = row[6]
            hour = row[7]

            if not isinstance(date, datetime) or type(hour) is not int:
                invalid_rows += 1

                if invalid_rows <= 5:
                    print(f"Unexpected row: {row[:8]}")

                continue

            valid_rows += 1
            dates.append(date)
            hours[hour] += 1
            keys[(date, hour)] += 1

            province_values = row[8:30]
            reported_total = row[30]

            if all(type(value) in (int, float) for value in province_values) and type(
                reported_total
            ) in (int, float):
                calculated_total = sum(province_values)

                difference = abs(calculated_total - reported_total)

                max_difference = max(max_difference, difference)

                totals_checked += 1

                if isclose(
                    calculated_total,
                    reported_total,
                    rel_tol=0.0,
                    abs_tol=0.01,
                ):
                    totals_matched += 1
                else:
                    totals_mismatched += 1

                    if totals_mismatched <= 5:
                        print(
                            f"Total mismatch: "
                            f"{date.date()} H{hour:02d} | "
                            f"Calculated: {calculated_total:.6f} | "
                            f"Reported: {reported_total:.6f} | "
                            f"Difference: {difference:.6f}"
                        )
            else:
                totals_skipped += 1

            for index in range(8, len(headers)):
                if index in unnamed_columns:
                    continue

                header = str(headers[index])
                value = row[index]

                if value is None:
                    missing_values[header] += 1
                elif type(value) not in (int, float):
                    non_numeric_values[header] += 1
                elif value < 0:
                    negative_values[header] += 1

        duplicate_keys = sum(count - 1 for count in keys.values() if count > 1)

        print("\n=== ROW QUALITY ===")
        print(f"Valid date/hour rows: {valid_rows}")
        print(f"Empty rows: {empty_rows}")
        print(f"Unexpected rows: {invalid_rows}")
        print(f"Duplicate date/hour keys: {duplicate_keys}")

        print("\n=== DATE RANGE ===")

        if dates:
            print(f"First date: {min(dates)}")
            print(f"Last date: {max(dates)}")
            print(f"Distinct dates: {len(set(dates))}")

        print("\n=== HOUR DISTRIBUTION ===")

        for hour, count in sorted(hours.items()):
            print(f"Hour {hour:02d}: {count}")

        print("\n=== STRUCTURAL QUALITY ===")
        print(f"Unnamed columns: {list(unnamed_columns.values())}")

        empty_unnamed_columns = [
            column_letter
            for column_letter in unnamed_columns.values()
            if unnamed_non_empty_values[column_letter] == 0
        ]

        print(f"Empty unnamed columns: {empty_unnamed_columns}")
        print(f"Unexpected values in unnamed columns: {dict(unnamed_non_empty_values)}")

        print("\n=== MISSING VALUES ===")
        print(dict(missing_values))

        print("\n=== NON-NUMERIC VALUES ===")
        print(dict(non_numeric_values))

        print("\n=== NEGATIVE VALUES ===")
        print(dict(negative_values))

        print("\n=== TOTAL CONSISTENCY ===")
        print(f"Totals checked: {totals_checked}")
        print(f"Totals matched: {totals_matched}")
        print(f"Totals mismatched: {totals_mismatched}")
        print(f"Totals skipped: {totals_skipped}")
        print(f"Maximum difference: {max_difference:.10f}")

    finally:
        workbook.close()


if __name__ == "__main__":
    main()
