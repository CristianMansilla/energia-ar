"""Preview the structure and contents of priority CAMMESA datasets."""

from pathlib import Path

from openpyxl import load_workbook

SOURCE_DIR = Path("data/bronze/cammesa/excel")

PRIORITY_FILES = (
    "Agentes MEM.xlsx",
    "Demanda Mensual.xlsx",
    "Demanda Horaria por Provincia.xlsx",
    "Generación Local Mensual.xlsx",
    "Potencia Instalada.xlsx",
    "Oferta Total Horaria.xlsx",
)

PREVIEW_ROWS = 12
PREVIEW_COLUMNS = 20


def main() -> None:
    for filename in PRIORITY_FILES:
        file = SOURCE_DIR / filename

        print("\n" + "=" * 100)
        print(f"FILE: {filename}")
        print("=" * 100)

        if not file.is_file():
            print("File not found.")
            continue

        workbook = load_workbook(
            file,
            read_only=True,
            data_only=True,
        )

        try:
            for sheet in workbook.worksheets:
                print(f"\nSHEET: {sheet.title}")
                print(f"Dimensions: {sheet.max_row} x {sheet.max_column}")
                print("-" * 100)

                rows = sheet.iter_rows(
                    min_row=1,
                    max_row=PREVIEW_ROWS,
                    max_col=PREVIEW_COLUMNS,
                    values_only=True,
                )

                for row_number, row in enumerate(rows, start=1):
                    values = [
                        f"{index}={value}"
                        for index, value in enumerate(row, start=1)
                        if value is not None
                    ]

                    print(f"Row {row_number:02d}: {' | '.join(values)}")
        finally:
            workbook.close()


if __name__ == "__main__":
    main()
