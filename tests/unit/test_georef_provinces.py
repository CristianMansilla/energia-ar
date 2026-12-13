"""Unit tests for the Georef province catalog extractor."""

import json
from pathlib import Path

import pytest

from energia_ar.ingestion.georef.provinces import (
    EXPECTED_PROVINCE_COUNT,
    ProvinceRecord,
    extract_provinces,
)

pytestmark = pytest.mark.unit


def build_provinces() -> list[dict[str, object]]:
    """Build a complete synthetic province catalog."""
    provinces: list[dict[str, object]] = [
        {"id": "02", "nombre": "Ciudad Autónoma de Buenos Aires"},
        {"id": "06", "nombre": "Buenos Aires"},
        {"id": "10", "nombre": "Catamarca"},
        {"id": "14", "nombre": "Córdoba"},
        {"id": "18", "nombre": "Corrientes"},
        {"id": "22", "nombre": "Chaco"},
        {"id": "26", "nombre": "Chubut"},
        {"id": "30", "nombre": "Entre Ríos"},
        {"id": "34", "nombre": "Formosa"},
        {"id": "38", "nombre": "Jujuy"},
        {"id": "42", "nombre": "La Pampa"},
        {"id": "46", "nombre": "La Rioja"},
        {"id": "50", "nombre": "Mendoza"},
        {"id": "54", "nombre": "Misiones"},
        {"id": "58", "nombre": "Neuquén"},
        {"id": "62", "nombre": "Río Negro"},
        {"id": "66", "nombre": "Salta"},
        {"id": "70", "nombre": "San Juan"},
        {"id": "74", "nombre": "San Luis"},
        {"id": "78", "nombre": "Santa Cruz"},
        {"id": "82", "nombre": "Santa Fe"},
        {"id": "86", "nombre": "Santiago del Estero"},
        {"id": "90", "nombre": "Tucumán"},
        {
            "id": "94",
            "nombre": "Tierra del Fuego, Antártida e Islas del Atlántico Sur",
        },
    ]

    return provinces


def build_payload(
    provinces: list[dict[str, object]],
) -> dict[str, object]:
    """Build a Georef-compatible JSON payload."""
    return {
        "cantidad": len(provinces),
        "inicio": 0,
        "parametros": {
            "campos": ["id", "nombre"],
            "max": 24,
            "orden": "id",
        },
        "provincias": provinces,
        "total": len(provinces),
    }


def write_json(
    tmp_path: Path,
    payload: object,
    *,
    encoding: str = "utf-8",
) -> Path:
    """Write a temporary JSON source file."""
    file_path = tmp_path / "provincias.json"

    file_path.write_text(
        json.dumps(payload, ensure_ascii=False),
        encoding=encoding,
    )

    return file_path


def test_extract_complete_catalog(tmp_path: Path) -> None:
    file_path = write_json(
        tmp_path,
        build_payload(build_provinces()),
    )

    records = extract_provinces(file_path)

    assert len(records) == EXPECTED_PROVINCE_COUNT
    assert len({record.province_code for record in records}) == 24
    assert len({record.province_name for record in records}) == 24

    assert records[0] == ProvinceRecord(
        province_code="02",
        province_name="Ciudad Autónoma de Buenos Aires",
    )

    assert (
        ProvinceRecord(
            province_code="18",
            province_name="Corrientes",
        )
        in records
    )


def test_preserves_leading_zero(tmp_path: Path) -> None:
    file_path = write_json(
        tmp_path,
        build_payload(build_provinces()),
    )

    records = extract_provinces(file_path)

    assert records[0].province_code == "02"
    assert records[1].province_code == "06"


def test_preserves_accented_names(tmp_path: Path) -> None:
    file_path = write_json(
        tmp_path,
        build_payload(build_provinces()),
    )

    records = extract_provinces(file_path)

    names = {record.province_name for record in records}

    assert "Córdoba" in names
    assert "Entre Ríos" in names
    assert "Neuquén" in names
    assert "Río Negro" in names
    assert "Tucumán" in names


def test_accepts_utf8_bom(tmp_path: Path) -> None:
    file_path = write_json(
        tmp_path,
        build_payload(build_provinces()),
        encoding="utf-8-sig",
    )

    records = extract_provinces(file_path)

    assert len(records) == EXPECTED_PROVINCE_COUNT


def test_trims_province_name(tmp_path: Path) -> None:
    provinces = build_provinces()
    provinces[4]["nombre"] = "  Corrientes  "

    file_path = write_json(
        tmp_path,
        build_payload(provinces),
    )

    records = extract_provinces(file_path)

    assert records[4].province_name == "Corrientes"


def test_missing_file_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        extract_provinces(tmp_path / "missing.json")


def test_invalid_json_is_rejected(tmp_path: Path) -> None:
    file_path = tmp_path / "provincias.json"
    file_path.write_text("{invalid json", encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        extract_provinces(file_path)


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        "invalid",
        123,
        True,
    ],
)
def test_invalid_root_is_rejected(
    tmp_path: Path,
    payload: object,
) -> None:
    file_path = write_json(tmp_path, payload)

    with pytest.raises(ValueError, match="JSON object"):
        extract_provinces(file_path)


@pytest.mark.parametrize(
    "provinces",
    [
        None,
        {},
        "invalid",
        123,
    ],
)
def test_invalid_provinces_list_is_rejected(
    tmp_path: Path,
    provinces: object,
) -> None:
    payload = build_payload(build_provinces())
    payload["provincias"] = provinces

    file_path = write_json(tmp_path, payload)

    with pytest.raises(ValueError, match="provinces list"):
        extract_provinces(file_path)


def test_missing_provinces_list_is_rejected(
    tmp_path: Path,
) -> None:
    payload = build_payload(build_provinces())
    del payload["provincias"]

    file_path = write_json(tmp_path, payload)

    with pytest.raises(ValueError, match="provinces list"):
        extract_provinces(file_path)


@pytest.mark.parametrize("count", [0, 1, 23, 25])
def test_incorrect_province_count_is_rejected(
    tmp_path: Path,
    count: int,
) -> None:
    provinces = build_provinces()[:count]

    if count == 25:
        provinces.append(
            {"id": "99", "nombre": "Extra province"},
        )

    file_path = write_json(
        tmp_path,
        build_payload(provinces),
    )

    with pytest.raises(ValueError, match="Expected 24 jurisdictions"):
        extract_provinces(file_path)


@pytest.mark.parametrize(
    ("field_name", "field_value"),
    [
        ("cantidad", 23),
        ("cantidad", "24"),
        ("cantidad", None),
        ("cantidad", True),
        ("cantidad", 24.0),
        ("total", 25),
        ("total", "24"),
        ("total", None),
        ("total", False),
        ("total", 24.0),
    ],
)
def test_invalid_metadata_is_rejected(
    tmp_path: Path,
    field_name: str,
    field_value: object,
) -> None:
    payload = build_payload(build_provinces())
    payload[field_name] = field_value

    file_path = write_json(tmp_path, payload)

    with pytest.raises(
        ValueError,
        match=f"Invalid Georef metadata field: {field_name}",
    ):
        extract_provinces(file_path)


@pytest.mark.parametrize(
    "offset",
    [1, -1, "0", None, False, 0.0],
)
def test_invalid_offset_is_rejected(
    tmp_path: Path,
    offset: object,
) -> None:
    payload = build_payload(build_provinces())
    payload["inicio"] = offset

    file_path = write_json(tmp_path, payload)

    with pytest.raises(ValueError, match="offset zero"):
        extract_provinces(file_path)


@pytest.mark.parametrize(
    "invalid_record",
    [None, [], "invalid", 123],
)
def test_invalid_province_record_is_rejected(
    tmp_path: Path,
    invalid_record: object,
) -> None:
    provinces: list[object] = list(build_provinces())
    provinces[0] = invalid_record

    payload = build_payload(build_provinces())
    payload["provincias"] = provinces

    file_path = write_json(tmp_path, payload)

    with pytest.raises(
        ValueError,
        match="Each province must be a JSON object",
    ):
        extract_provinces(file_path)


@pytest.mark.parametrize(
    "province_code",
    [
        None,
        2,
        "",
        "2",
        "002",
        "AB",
        "0A",
        "-2",
        " 2",
        "\uff10\uff12",
    ],
)
def test_invalid_province_code_is_rejected(
    tmp_path: Path,
    province_code: object,
) -> None:
    provinces = build_provinces()
    provinces[0]["id"] = province_code

    file_path = write_json(
        tmp_path,
        build_payload(provinces),
    )

    with pytest.raises(ValueError, match="Invalid province code"):
        extract_provinces(file_path)


@pytest.mark.parametrize(
    "province_name",
    [
        None,
        123,
        "",
        "   ",
        "A" * 101,
    ],
)
def test_invalid_province_name_is_rejected(
    tmp_path: Path,
    province_name: object,
) -> None:
    provinces = build_provinces()
    provinces[0]["nombre"] = province_name

    file_path = write_json(
        tmp_path,
        build_payload(provinces),
    )

    with pytest.raises(ValueError, match="Invalid province name"):
        extract_provinces(file_path)


def test_duplicate_province_code_is_rejected(
    tmp_path: Path,
) -> None:
    provinces = build_provinces()
    provinces[1]["id"] = "02"

    file_path = write_json(
        tmp_path,
        build_payload(provinces),
    )

    with pytest.raises(ValueError, match="Duplicate province code"):
        extract_provinces(file_path)


@pytest.mark.parametrize(
    "duplicate_name",
    [
        "Ciudad Autónoma de Buenos Aires",
        "CIUDAD AUTÓNOMA DE BUENOS AIRES",
        "  Ciudad Autónoma de Buenos Aires  ",
    ],
)
def test_duplicate_province_name_is_rejected(
    tmp_path: Path,
    duplicate_name: str,
) -> None:
    provinces = build_provinces()
    provinces[1]["nombre"] = duplicate_name

    file_path = write_json(
        tmp_path,
        build_payload(provinces),
    )

    with pytest.raises(ValueError, match="Duplicate province name"):
        extract_provinces(file_path)
