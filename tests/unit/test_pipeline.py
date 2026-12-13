"""Unit tests for the EnergiaAR pipeline orchestration."""

from dataclasses import dataclass
from pathlib import Path
from unittest.mock import MagicMock, Mock, call

import pytest

from energia_ar.config import DatabaseSettings
from energia_ar.orchestration.pipeline import PipelineResult, run_pipeline

pytestmark = pytest.mark.unit

MODULE_PATH = "energia_ar.orchestration.pipeline"


@dataclass(frozen=True, slots=True)
class PipelineMocks:
    """Group the mocked pipeline dependencies."""

    check_connection: MagicMock
    ingest_provinces: MagicMock
    ingest_hourly_demand: MagicMock
    create_connection: MagicMock
    load_aliases: MagicMock
    transform_demand: MagicMock
    connection: MagicMock
    georef_result: Mock
    cammesa_result: Mock
    core_result: Mock
    execution_order: Mock


@pytest.fixture
def settings() -> DatabaseSettings:
    """Provide an isolated database configuration."""
    return DatabaseSettings(
        host="127.0.0.1",
        port=5432,
        database="energia_test",
        user="test_user",
        password="test_password",
    )


@pytest.fixture
def source_files(tmp_path: Path) -> tuple[Path, Path]:
    """Create isolated source files for pipeline validation."""
    georef_file = tmp_path / "provincias.json"
    cammesa_file = tmp_path / "demanda.xlsx"

    georef_file.write_text("{}", encoding="utf-8")
    cammesa_file.touch()

    return georef_file, cammesa_file


@pytest.fixture
def dependencies(
    monkeypatch: pytest.MonkeyPatch,
) -> PipelineMocks:
    """Replace external pipeline dependencies with mocks."""
    georef_result = Mock(
        status="SUCCESS",
        run_id=10,
        rows_loaded=24,
    )

    cammesa_result = Mock(
        status="SUCCESS",
        run_id=20,
        rows_loaded=739200,
    )

    core_result = Mock(
        source_records=739200,
        selected_records=739200,
        rows_affected=739200,
        rows_unchanged=0,
    )

    connection = MagicMock()

    check_connection = MagicMock(return_value=True)
    ingest_provinces = MagicMock(return_value=georef_result)
    ingest_hourly_demand = MagicMock(return_value=cammesa_result)
    create_connection = MagicMock()
    load_aliases = MagicMock(return_value=22)
    transform_demand = MagicMock(return_value=core_result)

    create_connection.return_value.__enter__.return_value = connection
    create_connection.return_value.__exit__.return_value = False

    execution_order = Mock()

    execution_order.attach_mock(
        check_connection,
        "check_connection",
    )
    execution_order.attach_mock(
        ingest_provinces,
        "ingest_provinces",
    )
    execution_order.attach_mock(
        ingest_hourly_demand,
        "ingest_hourly_demand",
    )
    execution_order.attach_mock(
        create_connection,
        "create_connection",
    )
    execution_order.attach_mock(
        load_aliases,
        "load_aliases",
    )
    execution_order.attach_mock(
        transform_demand,
        "transform_demand",
    )

    monkeypatch.setattr(
        f"{MODULE_PATH}.check_connection",
        check_connection,
    )
    monkeypatch.setattr(
        f"{MODULE_PATH}.ingest_provinces",
        ingest_provinces,
    )
    monkeypatch.setattr(
        f"{MODULE_PATH}.ingest_hourly_demand",
        ingest_hourly_demand,
    )
    monkeypatch.setattr(
        f"{MODULE_PATH}.create_connection",
        create_connection,
    )
    monkeypatch.setattr(
        f"{MODULE_PATH}.load_cammesa_province_aliases",
        load_aliases,
    )
    monkeypatch.setattr(
        f"{MODULE_PATH}.transform_hourly_demand",
        transform_demand,
    )

    return PipelineMocks(
        check_connection=check_connection,
        ingest_provinces=ingest_provinces,
        ingest_hourly_demand=ingest_hourly_demand,
        create_connection=create_connection,
        load_aliases=load_aliases,
        transform_demand=transform_demand,
        connection=connection,
        georef_result=georef_result,
        cammesa_result=cammesa_result,
        core_result=core_result,
        execution_order=execution_order,
    )


def test_successful_pipeline(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
) -> None:
    """Verify that the pipeline returns all stage results."""
    result = run_pipeline(settings, *source_files)

    assert isinstance(result, PipelineResult)
    assert result.georef is dependencies.georef_result
    assert result.cammesa is dependencies.cammesa_result
    assert result.aliases_affected == 22
    assert result.core is dependencies.core_result
    assert result.elapsed_seconds >= 0


def test_pipeline_execution_order(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
) -> None:
    """Verify that stages execute in dependency order."""
    georef_file, cammesa_file = source_files

    run_pipeline(settings, georef_file, cammesa_file)

    dependencies.execution_order.assert_has_calls(
        [
            call.check_connection(settings),
            call.ingest_provinces(settings, georef_file),
            call.ingest_hourly_demand(settings, cammesa_file),
            call.create_connection(settings),
            call.create_connection().__enter__(),
            call.load_aliases(dependencies.connection),
            call.transform_demand(dependencies.connection),
            call.create_connection().__exit__(None, None, None),
        ],
        any_order=False,
    )


@pytest.mark.parametrize("missing_file_index", [0, 1])
def test_missing_source_file(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
    missing_file_index: int,
) -> None:
    """Reject missing files before accessing PostgreSQL."""
    source_files[missing_file_index].unlink()

    with pytest.raises(
        FileNotFoundError,
        match="Required source file not found",
    ):
        run_pipeline(settings, *source_files)

    assert dependencies.execution_order.mock_calls == []


def test_reject_directory_as_source_file(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
    tmp_path: Path,
) -> None:
    """Reject a directory instead of a source file."""
    directory = tmp_path / "invalid_source"
    directory.mkdir()

    with pytest.raises(FileNotFoundError):
        run_pipeline(
            settings,
            directory,
            source_files[1],
        )

    assert dependencies.execution_order.mock_calls == []


def test_database_unavailable(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
) -> None:
    """Stop execution when PostgreSQL is unavailable."""
    dependencies.check_connection.return_value = False

    with pytest.raises(
        ConnectionError,
        match="PostgreSQL connectivity check failed",
    ):
        run_pipeline(settings, *source_files)

    dependencies.check_connection.assert_called_once_with(settings)
    dependencies.ingest_provinces.assert_not_called()
    dependencies.ingest_hourly_demand.assert_not_called()
    dependencies.create_connection.assert_not_called()


@pytest.mark.parametrize(
    ("georef_status", "cammesa_status"),
    [
        ("SUCCESS", "SUCCESS"),
        ("SKIPPED", "SUCCESS"),
        ("SUCCESS", "SKIPPED"),
        ("SKIPPED", "SKIPPED"),
    ],
)
def test_pipeline_accepts_skipped_ingestions(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
    georef_status: str,
    cammesa_status: str,
) -> None:
    """Continue normalization when source ingestion is skipped."""
    dependencies.georef_result.status = georef_status
    dependencies.cammesa_result.status = cammesa_status

    if georef_status == "SKIPPED":
        dependencies.georef_result.rows_loaded = 0

    if cammesa_status == "SKIPPED":
        dependencies.cammesa_result.rows_loaded = 0

    result = run_pipeline(settings, *source_files)

    assert result.georef.status == georef_status
    assert result.cammesa.status == cammesa_status

    dependencies.load_aliases.assert_called_once_with(
        dependencies.connection,
    )
    dependencies.transform_demand.assert_called_once_with(
        dependencies.connection,
    )


def test_georef_failure_stops_pipeline(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
) -> None:
    """Stop subsequent stages when Georef ingestion fails."""
    dependencies.ingest_provinces.side_effect = ValueError(
        "Georef ingestion failed",
    )

    with pytest.raises(ValueError, match="Georef ingestion failed"):
        run_pipeline(settings, *source_files)

    dependencies.ingest_hourly_demand.assert_not_called()
    dependencies.create_connection.assert_not_called()
    dependencies.load_aliases.assert_not_called()
    dependencies.transform_demand.assert_not_called()


def test_cammesa_failure_stops_pipeline(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
) -> None:
    """Stop transformations when CAMMESA ingestion fails."""
    dependencies.ingest_hourly_demand.side_effect = ValueError(
        "CAMMESA ingestion failed",
    )

    with pytest.raises(ValueError, match="CAMMESA ingestion failed"):
        run_pipeline(settings, *source_files)

    dependencies.ingest_provinces.assert_called_once()
    dependencies.create_connection.assert_not_called()
    dependencies.load_aliases.assert_not_called()
    dependencies.transform_demand.assert_not_called()


def test_transformation_connection_failure(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
) -> None:
    """Propagate connection errors before transformations."""
    dependencies.create_connection.side_effect = ConnectionError(
        "Cannot create database connection",
    )

    with pytest.raises(
        ConnectionError,
        match="Cannot create database connection",
    ):
        run_pipeline(settings, *source_files)

    dependencies.ingest_provinces.assert_called_once()
    dependencies.ingest_hourly_demand.assert_called_once()
    dependencies.load_aliases.assert_not_called()
    dependencies.transform_demand.assert_not_called()


def test_alias_failure_stops_core_transformation(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
) -> None:
    """Stop the core transformation when alias loading fails."""
    error = ValueError("Missing canonical province codes")

    dependencies.load_aliases.side_effect = error

    with pytest.raises(
        ValueError,
        match="Missing canonical province codes",
    ):
        run_pipeline(settings, *source_files)

    dependencies.transform_demand.assert_not_called()

    exit_method = dependencies.create_connection.return_value.__exit__

    exit_method.assert_called_once()

    exit_args = exit_method.call_args.args

    assert exit_args[0] is ValueError
    assert exit_args[1] is error
    assert exit_args[2] is not None


def test_core_failure_propagates_to_transaction_context(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
) -> None:
    """Propagate transformation failures to the connection context."""
    error = ValueError("Unmapped CAMMESA provinces")

    dependencies.transform_demand.side_effect = error

    with pytest.raises(
        ValueError,
        match="Unmapped CAMMESA provinces",
    ):
        run_pipeline(settings, *source_files)

    dependencies.load_aliases.assert_called_once_with(
        dependencies.connection,
    )

    exit_method = dependencies.create_connection.return_value.__exit__

    exit_method.assert_called_once()

    exit_args = exit_method.call_args.args

    assert exit_args[0] is ValueError
    assert exit_args[1] is error
    assert exit_args[2] is not None


def test_pipeline_uses_shared_transformation_connection(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
) -> None:
    """Use the same connection for aliases and Core normalization."""
    run_pipeline(settings, *source_files)

    dependencies.create_connection.assert_called_once_with(settings)

    dependencies.load_aliases.assert_called_once_with(
        dependencies.connection,
    )

    dependencies.transform_demand.assert_called_once_with(
        dependencies.connection,
    )

    dependencies.create_connection.return_value.__exit__.assert_called_once_with(
        None,
        None,
        None,
    )


def test_pipeline_reports_unchanged_records(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
) -> None:
    """Preserve the metrics returned by an idempotent execution."""
    dependencies.georef_result.status = "SKIPPED"
    dependencies.georef_result.rows_loaded = 0

    dependencies.cammesa_result.status = "SKIPPED"
    dependencies.cammesa_result.rows_loaded = 0

    dependencies.load_aliases.return_value = 0

    dependencies.core_result.rows_affected = 0
    dependencies.core_result.rows_unchanged = 739200

    result = run_pipeline(settings, *source_files)

    assert result.aliases_affected == 0
    assert result.core.source_records == 739200
    assert result.core.selected_records == 739200
    assert result.core.rows_affected == 0
    assert result.core.rows_unchanged == 739200


def test_pipeline_execution_time(
    settings: DatabaseSettings,
    source_files: tuple[Path, Path],
    dependencies: PipelineMocks,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify that execution duration is calculated correctly."""
    timer = Mock(side_effect=[100.0, 106.5])

    monkeypatch.setattr(
        f"{MODULE_PATH}.perf_counter",
        timer,
    )

    result = run_pipeline(settings, *source_files)

    assert result.elapsed_seconds == 6.5
    assert timer.call_count == 2
