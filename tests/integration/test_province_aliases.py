"""Integration tests for CAMMESA province alias loading."""

from collections.abc import Iterator

import psycopg
import pytest
from psycopg.rows import TupleRow

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.transformations.province_aliases import (
    CAMMESA_PROVINCE_ALIASES,
    CAMMESA_SOURCE_CODE,
    load_cammesa_province_aliases,
)

pytestmark = pytest.mark.integration


@pytest.fixture
def connection() -> Iterator[psycopg.Connection[TupleRow]]:
    """Provide a database connection with automatic rollback."""
    database_connection = create_connection(
        DatabaseSettings.from_env(),
    )

    try:
        yield database_connection
    finally:
        database_connection.rollback()
        database_connection.close()


@pytest.fixture
def source_id(
    connection: psycopg.Connection[TupleRow],
) -> int:
    """Resolve the registered CAMMESA source."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT source_id
            FROM metadata.data_sources
            WHERE source_code = %s
            """,
            (CAMMESA_SOURCE_CODE,),
        )

        result = cursor.fetchone()

        assert result is not None

        return int(result[0])


@pytest.fixture
def catalog(
    connection: psycopg.Connection[TupleRow],
) -> None:
    """Ensure all required canonical codes exist for testing."""
    with connection.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO core.provinces (
                province_code,
                province_name
            )
            VALUES (%s, %s)
            ON CONFLICT (province_code) DO NOTHING
            """,
            [
                (province_code, f"Test Province {province_code}")
                for _, province_code in CAMMESA_PROVINCE_ALIASES
            ],
        )


@pytest.fixture
def prepared_source(
    connection: psycopg.Connection[TupleRow],
    source_id: int,
    catalog: None,
) -> int:
    """Prepare isolated aliases within the test transaction."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            DELETE FROM core.province_aliases
            WHERE source_id = %s
            """,
            (source_id,),
        )

    return source_id


def test_mapping_contains_22_provinces() -> None:
    """Verify the expected CAMMESA geographic coverage."""
    assert len(CAMMESA_PROVINCE_ALIASES) == 22


def test_mapping_has_unique_source_names() -> None:
    """Verify that external geographic names are unique."""
    names = {name for name, _ in CAMMESA_PROVINCE_ALIASES}

    assert len(names) == 22


def test_mapping_has_unique_province_codes() -> None:
    """Verify that each source name resolves to a distinct code."""
    codes = {code for _, code in CAMMESA_PROVINCE_ALIASES}

    assert len(codes) == 22


def test_load_all_aliases(
    connection: psycopg.Connection[TupleRow],
    prepared_source: int,
) -> None:
    """Verify that all CAMMESA aliases are persisted."""
    rows_loaded = load_cammesa_province_aliases(connection)

    assert rows_loaded == 22

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.province_aliases
            WHERE source_id = %s
            """,
            (prepared_source,),
        )

        assert cursor.fetchone() == (22,)


def test_persisted_mappings_match_definition(
    connection: psycopg.Connection[TupleRow],
    prepared_source: int,
) -> None:
    """Verify that every persisted mapping matches its definition."""
    assert load_cammesa_province_aliases(connection) == 22

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                source_province_name,
                province_code
            FROM core.province_aliases
            WHERE source_id = %s
            """,
            (prepared_source,),
        )

        actual_mappings = set(cursor.fetchall())

    assert actual_mappings == set(CAMMESA_PROVINCE_ALIASES)


@pytest.mark.parametrize(
    ("source_name", "expected_code"),
    [
        ("BUENOS AIRES", "06"),
        ("CORDOBA", "14"),
        ("CORRIENTES", "18"),
        ("ENTRE RIOS", "30"),
        ("NEUQUEN", "58"),
        ("RIO NEGRO", "62"),
        ("SGO.DEL ESTERO", "86"),
        ("TUCUMAN", "90"),
    ],
)
def test_resolve_geographic_alias(
    connection: psycopg.Connection[TupleRow],
    prepared_source: int,
    source_name: str,
    expected_code: str,
) -> None:
    """Verify known geographic names and abbreviations."""
    load_cammesa_province_aliases(connection)

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT p.province_code
            FROM core.province_aliases a
            JOIN core.provinces p
                ON p.province_code = a.province_code
            WHERE a.source_id = %s
                AND a.source_province_name = %s
            """,
            (prepared_source, source_name),
        )

        assert cursor.fetchone() == (expected_code,)


def test_repeated_load_does_not_create_duplicates(
    connection: psycopg.Connection[TupleRow],
    prepared_source: int,
) -> None:
    """Verify that unchanged aliases are not inserted again."""
    assert load_cammesa_province_aliases(connection) == 22

    assert load_cammesa_province_aliases(connection) == 0

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.province_aliases
            WHERE source_id = %s
            """,
            (prepared_source,),
        )

        assert cursor.fetchone() == (22,)


def test_update_incorrect_alias(
    connection: psycopg.Connection[TupleRow],
    prepared_source: int,
) -> None:
    """Verify that an incorrect existing mapping is corrected."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO core.province_aliases (
                source_id,
                source_province_name,
                province_code
            )
            VALUES (%s, %s, %s)
            """,
            (prepared_source, "CORRIENTES", "22"),
        )

    assert load_cammesa_province_aliases(connection) == 22

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT province_code
            FROM core.province_aliases
            WHERE source_id = %s
                AND source_province_name = %s
            """,
            (prepared_source, "CORRIENTES"),
        )

        assert cursor.fetchone() == ("18",)


def test_update_preserves_alias_identity(
    connection: psycopg.Connection[TupleRow],
    prepared_source: int,
) -> None:
    """Verify that corrections preserve the original alias identity."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO core.province_aliases (
                source_id,
                source_province_name,
                province_code
            )
            VALUES (%s, %s, %s)
            RETURNING province_alias_id, created_at
            """,
            (prepared_source, "CORRIENTES", "22"),
        )

        initial_record = cursor.fetchone()

        assert initial_record is not None

        load_cammesa_province_aliases(connection)

        cursor.execute(
            """
            SELECT province_alias_id, created_at
            FROM core.province_aliases
            WHERE source_id = %s
                AND source_province_name = %s
            """,
            (prepared_source, "CORRIENTES"),
        )

        assert cursor.fetchone() == initial_record


def test_missing_cammesa_source_is_rejected(
    connection: psycopg.Connection[TupleRow],
) -> None:
    """Reject loading when the CAMMESA source is unavailable."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE metadata.data_sources
            SET source_code = 'CAMMESA_TEST_DISABLED'
            WHERE source_code = %s
            """,
            (CAMMESA_SOURCE_CODE,),
        )

    with pytest.raises(
        ValueError,
        match="CAMMESA source is not registered",
    ):
        load_cammesa_province_aliases(connection)


def test_missing_canonical_province_is_rejected(
    connection: psycopg.Connection[TupleRow],
    prepared_source: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject aliases referencing unavailable canonical codes."""
    monkeypatch.setattr(
        "energia_ar.transformations.province_aliases.CAMMESA_PROVINCE_ALIASES",
        (
            ("CORRIENTES", "18"),
            ("UNKNOWN PROVINCE", "TEST999"),
        ),
    )

    with pytest.raises(
        ValueError,
        match="Missing canonical province codes: TEST999",
    ):
        load_cammesa_province_aliases(connection)

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.province_aliases
            WHERE source_id = %s
            """,
            (prepared_source,),
        )

        assert cursor.fetchone() == (0,)


def test_reject_unknown_province_code(
    connection: psycopg.Connection[TupleRow],
    prepared_source: int,
) -> None:
    """Enforce the canonical province foreign key."""
    with (
        pytest.raises(psycopg.errors.ForeignKeyViolation),
        connection.transaction(),
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            INSERT INTO core.province_aliases (
                source_id,
                source_province_name,
                province_code
            )
            VALUES (%s, %s, %s)
            """,
            (prepared_source, "UNKNOWN PROVINCE", "TEST999"),
        )


def test_reject_unknown_source(
    connection: psycopg.Connection[TupleRow],
    catalog: None,
) -> None:
    """Enforce the external source foreign key."""
    with (
        pytest.raises(psycopg.errors.ForeignKeyViolation),
        connection.transaction(),
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            INSERT INTO core.province_aliases (
                source_id,
                source_province_name,
                province_code
            )
            VALUES (%s, %s, %s)
            """,
            (9223372036854775807, "CORRIENTES", "18"),
        )


@pytest.mark.parametrize("invalid_name", ["", "   "])
def test_reject_blank_alias_name(
    connection: psycopg.Connection[TupleRow],
    prepared_source: int,
    invalid_name: str,
) -> None:
    """Enforce the nonblank geographic alias constraint."""
    with (
        pytest.raises(psycopg.errors.CheckViolation),
        connection.transaction(),
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            INSERT INTO core.province_aliases (
                source_id,
                source_province_name,
                province_code
            )
            VALUES (%s, %s, %s)
            """,
            (prepared_source, invalid_name, "18"),
        )


def test_reject_duplicate_source_alias(
    connection: psycopg.Connection[TupleRow],
    prepared_source: int,
) -> None:
    """Enforce uniqueness of geographic names per source."""
    load_cammesa_province_aliases(connection)

    with (
        pytest.raises(psycopg.errors.UniqueViolation),
        connection.transaction(),
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
            INSERT INTO core.province_aliases (
                source_id,
                source_province_name,
                province_code
            )
            VALUES (%s, %s, %s)
            """,
            (prepared_source, "CORRIENTES", "18"),
        )


def test_failed_load_does_not_leave_partial_aliases(
    connection: psycopg.Connection[TupleRow],
    prepared_source: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify rollback when PostgreSQL rejects an alias."""
    monkeypatch.setattr(
        "energia_ar.transformations.province_aliases.CAMMESA_PROVINCE_ALIASES",
        (
            ("CORRIENTES", "18"),
            ("", "22"),
        ),
    )

    with (
        pytest.raises(psycopg.errors.CheckViolation),
        connection.transaction(),
    ):
        load_cammesa_province_aliases(connection)

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.province_aliases
            WHERE source_id = %s
            """,
            (prepared_source,),
        )

        assert cursor.fetchone() == (0,)


def test_load_can_be_rolled_back(
    connection: psycopg.Connection[TupleRow],
    prepared_source: int,
) -> None:
    """Verify that the alias loader does not commit independently."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.province_aliases
            WHERE source_id = %s
            """,
            (prepared_source,),
        )

        assert cursor.fetchone() == (0,)

    with connection.transaction(force_rollback=True):
        assert load_cammesa_province_aliases(connection) == 22

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM core.province_aliases
                WHERE source_id = %s
                """,
                (prepared_source,),
            )

            assert cursor.fetchone() == (22,)

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM core.province_aliases
            WHERE source_id = %s
            """,
            (prepared_source,),
        )

        assert cursor.fetchone() == (0,)
