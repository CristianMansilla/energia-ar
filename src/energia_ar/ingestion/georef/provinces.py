"""Extract and validate the official Georef province catalog."""

import json
from dataclasses import dataclass
from pathlib import Path

EXPECTED_PROVINCE_COUNT = 24


@dataclass(frozen=True, slots=True)
class ProvinceRecord:
    """Represent a validated Argentine jurisdiction."""

    province_code: str
    province_name: str


def extract_provinces(file_path: Path) -> list[ProvinceRecord]:
    """Extract and validate provinces from a Georef JSON file."""

    with file_path.open("r", encoding="utf-8-sig") as source_file:
        payload: object = json.load(source_file)

    if not isinstance(payload, dict):
        raise ValueError("The Georef payload must be a JSON object.")

    provinces = payload.get("provincias")

    if not isinstance(provinces, list):
        raise ValueError("The Georef payload must contain a provinces list.")

    if len(provinces) != EXPECTED_PROVINCE_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_PROVINCE_COUNT} jurisdictions, received {len(provinces)}."
        )

    for field_name in ("cantidad", "total"):
        field_value = payload.get(field_name)

        if type(field_value) is not int or field_value != len(provinces):
            raise ValueError(f"Invalid Georef metadata field: {field_name}.")

    if type(payload.get("inicio")) is not int or payload["inicio"] != 0:
        raise ValueError("The Georef catalog must start at offset zero.")

    records: list[ProvinceRecord] = []
    seen_codes: set[str] = set()
    seen_names: set[str] = set()

    for province in provinces:
        if not isinstance(province, dict):
            raise ValueError("Each province must be a JSON object.")

        province_code = province.get("id")
        province_name = province.get("nombre")

        if (
            not isinstance(province_code, str)
            or len(province_code) != 2
            or not province_code.isascii()
            or not province_code.isdigit()
        ):
            raise ValueError(f"Invalid province code: {province_code!r}.")

        if not isinstance(province_name, str):
            raise ValueError(f"Invalid province name: {province_name!r}.")

        province_name = province_name.strip()

        if not province_name or len(province_name) > 100:
            raise ValueError(f"Invalid province name: {province_name!r}.")

        if province_code in seen_codes:
            raise ValueError(f"Duplicate province code: {province_code}.")

        normalized_name = province_name.casefold()

        if normalized_name in seen_names:
            raise ValueError(f"Duplicate province name: {province_name}.")

        seen_codes.add(province_code)
        seen_names.add(normalized_name)

        records.append(
            ProvinceRecord(
                province_code=province_code,
                province_name=province_name,
            )
        )

    return records
