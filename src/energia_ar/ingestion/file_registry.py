"""Source file identification and registration."""

import hashlib
from pathlib import Path

import psycopg
from psycopg.rows import TupleRow


def calculate_sha256(file_path: Path) -> str:
    """Calculate the SHA-256 checksum of a file."""
    with file_path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def register_source_file(
    connection: psycopg.Connection[TupleRow],
    source_code: str,
    file_path: Path,
) -> int:
    """Register a source file version and return its identifier."""

    file_hash = calculate_sha256(file_path)
    size_bytes = file_path.stat().st_size

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT source_id
            FROM metadata.data_sources
            WHERE source_code = %s
            """,
            (source_code,),
        )

        source = cursor.fetchone()

        if source is None:
            raise ValueError(f"Unknown data source: {source_code}")

        source_id = source[0]

        cursor.execute(
            """
            INSERT INTO metadata.source_files (
                source_id,
                file_name,
                file_path,
                sha256,
                size_bytes
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (source_id, file_name, sha256)
            DO NOTHING
            RETURNING file_id
            """,
            (
                source_id,
                file_path.name,
                file_path.as_posix(),
                file_hash,
                size_bytes,
            ),
        )

        registered_file = cursor.fetchone()

        if registered_file is not None:
            return int(registered_file[0])

        cursor.execute(
            """
            SELECT file_id
            FROM metadata.source_files
            WHERE source_id = %s
                AND file_name = %s
                AND sha256 = %s
            """,
            (
                source_id,
                file_path.name,
                file_hash,
            ),
        )

        existing_file = cursor.fetchone()

        if existing_file is None:
            raise RuntimeError("Unable to retrieve registered source file.")

        return int(existing_file[0])
