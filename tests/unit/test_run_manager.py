"""Unit tests for ingestion execution management."""

from unittest.mock import MagicMock

import psycopg
import pytest

from energia_ar.ingestion.run_manager import (
    complete_ingestion_run,
    fail_ingestion_run,
    has_successful_run,
    skip_ingestion_run,
    start_ingestion_run,
)

pytestmark = pytest.mark.unit


@pytest.fixture
def connection() -> MagicMock:
    """Create a mocked PostgreSQL connection."""
    return MagicMock(spec=psycopg.Connection)


@pytest.mark.parametrize("pipeline_name", ["", " ", "   "])
def test_start_ingestion_run_rejects_blank_pipeline(
    connection: MagicMock,
    pipeline_name: str,
) -> None:
    """Reject blank pipeline names before executing SQL."""
    with pytest.raises(
        ValueError,
        match="Pipeline name must not be empty",
    ):
        start_ingestion_run(connection, 1, pipeline_name)

    connection.cursor.assert_not_called()


@pytest.mark.parametrize("pipeline_name", ["", " ", "   "])
def test_skip_ingestion_run_rejects_blank_pipeline(
    connection: MagicMock,
    pipeline_name: str,
) -> None:
    """Reject blank pipeline names when skipping a run."""
    with pytest.raises(
        ValueError,
        match="Pipeline name must not be empty",
    ):
        skip_ingestion_run(connection, 1, pipeline_name)

    connection.cursor.assert_not_called()


@pytest.mark.parametrize(
    ("rows_read", "rows_loaded", "rows_rejected"),
    [
        (-1, 0, 0),
        (0, -1, 0),
        (0, 0, -1),
    ],
)
def test_complete_ingestion_run_rejects_negative_counters(
    connection: MagicMock,
    rows_read: int,
    rows_loaded: int,
    rows_rejected: int,
) -> None:
    """Reject negative counters before updating a run."""
    with pytest.raises(
        ValueError,
        match="Ingestion counters must not be negative",
    ):
        complete_ingestion_run(
            connection,
            1,
            rows_read,
            rows_loaded,
            rows_rejected,
        )

    connection.cursor.assert_not_called()


@pytest.mark.parametrize("error_message", ["", " ", "   "])
def test_fail_ingestion_run_rejects_blank_error(
    connection: MagicMock,
    error_message: str,
) -> None:
    """Require a meaningful ingestion error message."""
    with pytest.raises(
        ValueError,
        match="Error message must not be empty",
    ):
        fail_ingestion_run(connection, 1, error_message)

    connection.cursor.assert_not_called()


@pytest.mark.parametrize(
    ("rows_read", "rows_rejected"),
    [
        (-1, 0),
        (0, -1),
    ],
)
def test_fail_ingestion_run_rejects_negative_counters(
    connection: MagicMock,
    rows_read: int,
    rows_rejected: int,
) -> None:
    """Reject negative counters when registering failures."""
    with pytest.raises(
        ValueError,
        match="Ingestion counters must not be negative",
    ):
        fail_ingestion_run(
            connection,
            1,
            "Test failure",
            rows_read,
            rows_rejected,
        )

    connection.cursor.assert_not_called()


def test_has_successful_run_without_query_result(
    connection: MagicMock,
) -> None:
    """Handle an unexpected missing query result."""
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None

    with pytest.raises(
        RuntimeError,
        match="Unable to check ingestion history",
    ):
        has_successful_run(connection, 1, "test_pipeline")


def test_start_ingestion_run_without_returned_id(
    connection: MagicMock,
) -> None:
    """Handle an unexpected missing execution identifier."""
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None

    with pytest.raises(
        RuntimeError,
        match="Unable to start ingestion run",
    ):
        start_ingestion_run(connection, 1, "test_pipeline")


def test_skip_ingestion_run_without_returned_id(
    connection: MagicMock,
) -> None:
    """Handle an unexpected missing skipped run identifier."""
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None

    with pytest.raises(
        RuntimeError,
        match="Unable to register skipped ingestion",
    ):
        skip_ingestion_run(connection, 1, "test_pipeline")
