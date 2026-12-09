"""Inspect the structure of CAMMESA Excel workbooks."""

from pathlib import Path

from openpyxl import load_workbook

SOURCE_DIR = Path("data/bronze/cammesa/excel")


def main() -> None:
    files = sorted(SOURCE_DIR.rglob("*.xlsx"))

    print(f"Total Excel files: {len(files)}")

    for file in files:
        print("\n" + "=" * 80)
        print(f"File: {file.name}")
        print(f"Size: {file.stat().st_size:,} bytes")

        workbook = load_workbook(
            file,
            read_only=True,
            data_only=True,
        )

        try:
            print(f"Sheets: {len(workbook.sheetnames)}")

            for sheet in workbook.worksheets:
                print(f"  Sheet: {sheet.title}")
                print(f"  Rows: {sheet.max_row}")
                print(f"  Columns: {sheet.max_column}")
                print("-" * 40)
        finally:
            workbook.close()


if __name__ == "__main__":
    main()
