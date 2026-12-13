"""Integration tests for Georef province loading."""

from collections.abc import Iterator
from dataclasses import replace

import psycopg
import pytest
from psycopg.rows import TupleRow

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.ingestion.georef.provinces import ProvinceRecord
from energia_ar.ingestion.georef.provinces_loader import load_provinces

pytestmark = pytest.mark.integration


@pytest.fixture
def connection() -> Iterator[psycopg.Connection[TupleRow]]:
    """Provide a database connection with automatic rollback."""
    database_connection = create_connection(DatabaseSettings.from_env())

    try:
        yield database_connection
    finally:
        database_connection.rollback()
        database_connection.close()


@pytest.fixture
def record() -> ProvinceRecord:
    """Provide an isolated synthetic province record."""
    return ProvinceRecord(
        province_code="T01",
        province_name="Test Province One",
    )


def test_load_province(
    connection: psycopg.Connection[TupleRow],
    record: ProvinceRecord,
) -> None:
    """Verify that a province is persisted correctly."""
    rows_loaded = load_provinces(
        connection,
        [record],
    )

    assert rows_loaded == 1

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                province_code,
                province_name
            FROM core.provinces
            WHERE province_code = %s
            """,
            (record.province_code,),
        )

        assert cursor.fetchone() == (
            record.province_code,
            record.province_name,
        )


def test_load_multiple_provinces(
    connection: psycopg.Connection[TupleRow],
    record: ProvinceRecord,
) -> None:
    """Verify that multiple provinces are loaded correctly."""
    records = [
        record,
        ProvinceRecord(
            province_code="T02",
            province_name="Test Province Two",
        ),
        ProvinceRecord(
            province_code="T03",
            province_name="Test Province Three",
        ),
    ]

    rows_loaded = load_provinces(
        connection,
        records,
    )

    assert rows_loaded == 3

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.provinces
            WHERE province_code IN ('T01', 'T02', 'T03')
            """
        )

        assert cursor.fetchone() == (3,)


def test_load_empty_records(
    connection: psycopg.Connection[TupleRow],
) -> None:
    """Verify that an empty collection loads no records."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM core.provinces")

        initial_count = cursor.fetchone()

        assert load_provinces(connection, []) == 0

        cursor.execute("SELECT COUNT(*) FROM core.provinces")

        assert cursor.fetchone() == initial_count


def test_repeated_load_does_not_create_duplicates(
    connection: psycopg.Connection[TupleRow],
    record: ProvinceRecord,
) -> None:
    """Verify idempotent persistence by province code."""
    assert load_provinces(connection, [record]) == 1
    assert load_provinces(connection, [record]) == 1

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.provinces
            WHERE province_code = %s
            """,
            (record.province_code,),
        )

        assert cursor.fetchone() == (1,)


def test_update_existing_province_name(
    connection: psycopg.Connection[TupleRow],
    record: ProvinceRecord,
) -> None:
    """Verify that UPSERT updates an existing province name."""
    assert load_provinces(connection, [record]) == 1

    updated_record = replace(
        record,
        province_name="Updated Test Province",
    )

    assert (
        load_provinces(
            connection,
            [updated_record],
        )
        == 1
    )

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT province_name
            FROM core.provinces
            WHERE province_code = %s
            """,
            (record.province_code,),
        )

        assert cursor.fetchone() == (updated_record.province_name,)


def test_update_preserves_province_id(
    connection: psycopg.Connection[TupleRow],
    record: ProvinceRecord,
) -> None:
    """Verify that updating a province preserves its surrogate key."""
    assert load_provinces(connection, [record]) == 1

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT province_id, created_at
            FROM core.provinces
            WHERE province_code = %s
            """,
            (record.province_code,),
        )

        initial_record = cursor.fetchone()

        assert initial_record is not None

        updated_record = replace(
            record,
            province_name="Updated Test Province",
        )

        assert (
            load_provinces(
                connection,
                [updated_record],
            )
            == 1
        )

        cursor.execute(
            """
            SELECT province_id, created_at
            FROM core.provinces
            WHERE province_code = %s
            """,
            (record.province_code,),
        )

        assert cursor.fetchone() == initial_record


@pytest.mark.parametrize("invalid_code", ["", "   "])
def test_reject_blank_province_code(
    connection: psycopg.Connection[TupleRow],
    record: ProvinceRecord,
    invalid_code: str,
) -> None:
    """Enforce the nonblank province code constraint."""
    invalid_record = replace(
        record,
        province_code=invalid_code,
    )

    with pytest.raises(psycopg.errors.CheckViolation):
        load_provinces(
            connection,
            [invalid_record],
        )


@pytest.mark.parametrize("invalid_name", ["", "   "])
def test_reject_blank_province_name(
    connection: psycopg.Connection[TupleRow],
    record: ProvinceRecord,
    invalid_name: str,
) -> None:
    """Enforce the nonblank province name constraint."""
    invalid_record = replace(
        record,
        province_name=invalid_name,
    )

    with pytest.raises(psycopg.errors.CheckViolation):
        load_provinces(
            connection,
            [invalid_record],
        )


def test_reject_province_code_too_long(
    connection: psycopg.Connection[TupleRow],
    record: ProvinceRecord,
) -> None:
    """Enforce the maximum province code length."""
    invalid_record = replace(
        record,
        province_code="A" * 11,
    )

    with pytest.raises(
        psycopg.errors.StringDataRightTruncation,
    ):
        load_provinces(
            connection,
            [invalid_record],
        )


def test_reject_province_name_too_long(
    connection: psycopg.Connection[TupleRow],
    record: ProvinceRecord,
) -> None:
    """Enforce the maximum province name length."""
    invalid_record = replace(
        record,
        province_name="A" * 101,
    )

    with pytest.raises(
        psycopg.errors.StringDataRightTruncation,
    ):
        load_provinces(
            connection,
            [invalid_record],
        )


def test_reject_duplicate_province_name(
    connection: psycopg.Connection[TupleRow],
    record: ProvinceRecord,
) -> None:
    """Enforce unique names across different province codes."""
    assert load_provinces(connection, [record]) == 1

    duplicate_record = replace(
        record,
        province_code="T02",
    )

    with pytest.raises(psycopg.errors.UniqueViolation):
        load_provinces(
            connection,
            [duplicate_record],
        )


def test_failed_load_does_not_leave_partial_records(
    connection: psycopg.Connection[TupleRow],
    record: ProvinceRecord,
) -> None:
    """Verify atomic loading when PostgreSQL rejects a record."""
    invalid_record = ProvinceRecord(
        province_code="T02",
        province_name="",
    )

    with (
        pytest.raises(psycopg.errors.CheckViolation),
        connection.transaction(),
    ):
        load_provinces(
            connection,
            [record, invalid_record],
        )

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.provinces
            WHERE province_code IN ('T01', 'T02')
            """
        )

        assert cursor.fetchone() == (0,)


def test_load_can_be_rolled_back(
    connection: psycopg.Connection[TupleRow],
    record: ProvinceRecord,
) -> None:
    """Verify that the loader does not commit independently."""
    assert load_provinces(connection, [record]) == 1

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.provinces
            WHERE province_code = %s
            """,
            (record.province_code,),
        )

        assert cursor.fetchone() == (1,)

    connection.rollback()

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.provinces
            WHERE province_code = %s
            """,
            (record.province_code,),
        )

        assert cursor.fetchone() == (0,)
