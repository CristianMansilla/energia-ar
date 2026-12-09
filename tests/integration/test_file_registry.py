"""Integration tests for source file registration."""

from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg.rows import TupleRow

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.ingestion.file_registry import (
    calculate_sha256,
    register_source_file,
)

pytestmark = pytest.mark.integration


@pytest.fixture
def connection() -> Iterator[psycopg.Connection[TupleRow]]:
    """Provide a database connection with rollback after each test."""
    database_settings = DatabaseSettings.from_env()
    connection = create_connection(database_settings)

    try:
        yield connection
    finally:
        connection.rollback()
        connection.close()


@pytest.fixture
def source_code(
    connection: psycopg.Connection[TupleRow],
) -> str:
    """Create an isolated data source for integration tests."""
    code = f"TEST_{uuid4().hex}"

    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO metadata.data_sources (
                source_code,
                source_name
            )
            VALUES (%s, %s)
            """,
            (code, "Integration test source"),
        )

    return code


@pytest.fixture
def source_file(tmp_path: Path) -> Path:
    """Create a temporary source file."""
    file_path = tmp_path / "dataset.txt"
    file_path.write_bytes(b"energia-ar integration test")

    return file_path


def test_register_new_source_file(
    connection: psycopg.Connection[TupleRow],
    source_code: str,
    source_file: Path,
) -> None:
    """Verify that a new source file receives an identifier."""
    file_id = register_source_file(
        connection,
        source_code,
        source_file,
    )

    assert isinstance(file_id, int)
    assert file_id > 0

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM metadata.source_files
            WHERE file_id = %s
            """,
            (file_id,),
        )

        assert cursor.fetchone() == (1,)


def test_register_same_file_is_idempotent(
    connection: psycopg.Connection[TupleRow],
    source_code: str,
    source_file: Path,
) -> None:
    """Verify that repeated registration does not duplicate files."""
    first_id = register_source_file(
        connection,
        source_code,
        source_file,
    )

    second_id = register_source_file(
        connection,
        source_code,
        source_file,
    )

    assert first_id == second_id

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM metadata.source_files AS sf
            JOIN metadata.data_sources AS ds
                ON ds.source_id = sf.source_id
            WHERE ds.source_code = %s
            """,
            (source_code,),
        )

        assert cursor.fetchone() == (1,)


def test_modified_file_creates_new_version(
    connection: psycopg.Connection[TupleRow],
    source_code: str,
    source_file: Path,
) -> None:
    """Verify that changed content creates a new file version."""
    first_id = register_source_file(
        connection,
        source_code,
        source_file,
    )

    source_file.write_bytes(b"updated dataset content")

    second_id = register_source_file(
        connection,
        source_code,
        source_file,
    )

    assert first_id != second_id

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*), COUNT(DISTINCT sha256)
            FROM metadata.source_files AS sf
            JOIN metadata.data_sources AS ds
                ON ds.source_id = sf.source_id
            WHERE ds.source_code = %s
            """,
            (source_code,),
        )

        assert cursor.fetchone() == (2, 2)


def test_registered_file_metadata(
    connection: psycopg.Connection[TupleRow],
    source_code: str,
    source_file: Path,
) -> None:
    """Verify that registered metadata matches the original file."""
    file_id = register_source_file(
        connection,
        source_code,
        source_file,
    )

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                ds.source_code,
                sf.file_name,
                sf.file_path,
                sf.sha256,
                sf.size_bytes
            FROM metadata.source_files AS sf
            JOIN metadata.data_sources AS ds
                ON ds.source_id = sf.source_id
            WHERE sf.file_id = %s
            """,
            (file_id,),
        )

        result = cursor.fetchone()

        assert result == (
            source_code,
            source_file.name,
            source_file.as_posix(),
            calculate_sha256(source_file),
            source_file.stat().st_size,
        )


def test_register_unknown_source(
    connection: psycopg.Connection[TupleRow],
    source_file: Path,
) -> None:
    """Verify that unknown data sources are rejected."""
    unknown_source = f"UNKNOWN_{uuid4().hex}"

    with pytest.raises(ValueError, match="Unknown data source"):
        register_source_file(
            connection,
            unknown_source,
            source_file,
        )
