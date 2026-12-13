"""Monthly balance integration checks, gated to a dedicated disposable database."""

import os
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import load_workbook

from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.ingestion.cammesa import monthly_balance_pipeline
from energia_ar.ingestion.cammesa.monthly_balance import MonthlyBalanceValidationError
from energia_ar.ingestion.cammesa.monthly_balance_pipeline import ingest_monthly_balance
from energia_ar.orchestration.monthly_balance import run_monthly_balance_pipeline
from tests.unit.test_monthly_balance import create_balance_file, set_formula_cache


@pytest.fixture
def isolated_settings() -> DatabaseSettings:
    """Refuse integration mutations unless the explicit disposable DB is selected."""
    name = os.getenv("MONTHLY_BALANCE_TEST_DATABASE")
    if not name:
        pytest.skip("Set MONTHLY_BALANCE_TEST_DATABASE to a disposable database name.")
    settings = DatabaseSettings.from_env()
    if settings.database != name or not name.endswith("_test"):
        pytest.fail("Monthly balance integration tests require an isolated *_test database.")
    return settings


@pytest.mark.integration
def test_ingestion_core_lineage_and_idempotence(
    isolated_settings: DatabaseSettings, tmp_path: Path
) -> None:
    path = tmp_path / "monthly_balance.xlsx"
    create_balance_file(path)
    first = run_monthly_balance_pipeline(isolated_settings, path)
    assert first.ingestion.status == "SUCCESS"
    assert first.ingestion.rows_read == 26
    assert first.ingestion.rows_loaded == 26
    assert first.core.rows_affected == 22

    with create_connection(isolated_settings) as connection, connection.cursor() as cursor:
        cursor.execute(
            "SELECT count(*), count(*) FILTER (WHERE is_total) "
            "FROM staging.monthly_balance_values WHERE run_id = %s",
            (first.ingestion.run_id,),
        )
        assert cursor.fetchone() == (26, 4)
        cursor.execute("SELECT count(*) FROM core.monthly_balance_values")
        core_count = cursor.fetchone()
        assert core_count is not None and core_count[0] >= 22
        cursor.execute(
            """
            SELECT c.value_gwh, v.source_row_number, r.run_id, f.file_id, s.source_code
            FROM core.monthly_balance_values c
            JOIN staging.monthly_balance_values v ON v.staging_id = c.staging_id
            JOIN metadata.ingestion_runs r ON r.run_id = v.run_id
            JOIN metadata.source_files f ON f.file_id = r.file_id
            JOIN metadata.data_sources s ON s.source_id = f.source_id
            WHERE v.metric_name = 'Exportacion' AND v.period_month = '2023-01-01'
            """
        )
        assert cursor.fetchone() == (
            Decimal("-1"),
            7,
            first.ingestion.run_id,
            first.ingestion.file_id,
            "CAMMESA",
        )

    second = run_monthly_balance_pipeline(isolated_settings, path)
    assert second.ingestion.status == "SKIPPED"
    assert second.core.rows_affected == 0
    assert second.core.rows_unchanged >= 22


@pytest.mark.integration
def test_invalid_total_rolls_back_staging_and_records_failure(
    isolated_settings: DatabaseSettings, tmp_path: Path
) -> None:
    path = tmp_path / "invalid_balance.xlsx"
    create_balance_file(path)
    set_formula_cache(path, {"C11": "999"})
    with pytest.raises(MonthlyBalanceValidationError, match="DEMANDA components"):
        ingest_monthly_balance(isolated_settings, path)
    with create_connection(isolated_settings) as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT r.run_id, r.status, r.rows_loaded
            FROM metadata.ingestion_runs r
            JOIN metadata.source_files f ON f.file_id = r.file_id
            WHERE f.file_name = %s
            ORDER BY r.run_id DESC LIMIT 1
            """,
            (path.name,),
        )
        run = cursor.fetchone()
        assert run is not None
        assert run[1:] == ("FAILED", 0)
        cursor.execute(
            "SELECT count(*) FROM staging.monthly_balance_values WHERE run_id = %s", (run[0],)
        )
        assert cursor.fetchone() == (0,)


@pytest.mark.integration
def test_new_file_version_updates_values_and_lineage(
    isolated_settings: DatabaseSettings, tmp_path: Path
) -> None:
    path = tmp_path / "versioned_balance.xlsx"
    create_balance_file(path)
    first = run_monthly_balance_pipeline(isolated_settings, path)
    assert first.ingestion.status == "SUCCESS"

    workbook = load_workbook(path)
    sheet = workbook.active
    assert sheet is not None
    sheet["C5"] = 3
    sheet["C12"] = 2
    workbook.save(path)
    workbook.close()
    set_formula_cache(path, {"C11": "6", "C17": "6", "D11": "6", "D17": "6"})

    second = run_monthly_balance_pipeline(isolated_settings, path)
    assert second.ingestion.status == "SUCCESS"
    assert second.ingestion.file_id != first.ingestion.file_id
    # All 22 source cells in this version replace their previous lineage;
    # two values changed and the other twenty retain their numeric value.
    assert second.core.rows_affected == 22
    with create_connection(isolated_settings) as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT m.balance_side, v.value_gwh, s.run_id
            FROM core.monthly_balance_values v
            JOIN core.monthly_balance_metrics m USING(metric_id)
            JOIN staging.monthly_balance_values s ON s.staging_id = v.staging_id
            WHERE v.period_month = '2023-01-01'
              AND m.metric_name IN ('Distribuidor', 'Térmica')
            ORDER BY m.balance_side
            """
        )
        assert cursor.fetchall() == [
            ("DEMANDA", Decimal("3"), second.ingestion.run_id),
            ("OFERTA", Decimal("2"), second.ingestion.run_id),
        ]


@pytest.mark.integration
def test_metadata_failure_rolls_back_copied_rows(
    isolated_settings: DatabaseSettings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "metadata_failure.xlsx"
    create_balance_file(path)

    def fail_completion(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("Simulated metadata write failure")

    monkeypatch.setattr(monthly_balance_pipeline, "complete_ingestion_run", fail_completion)
    with pytest.raises(RuntimeError, match="Simulated metadata"):
        ingest_monthly_balance(isolated_settings, path)

    with create_connection(isolated_settings) as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT r.run_id, r.status, r.rows_loaded
            FROM metadata.ingestion_runs r
            JOIN metadata.source_files f ON f.file_id = r.file_id
            WHERE f.file_name = %s
            ORDER BY r.run_id DESC LIMIT 1
            """,
            (path.name,),
        )
        run = cursor.fetchone()
        assert run is not None
        assert run[1:] == ("FAILED", 0)
        cursor.execute(
            "SELECT count(*) FROM staging.monthly_balance_values WHERE run_id = %s", (run[0],)
        )
        assert cursor.fetchone() == (0,)
