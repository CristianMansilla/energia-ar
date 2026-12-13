"""Dedicated-database checks for the independent monthly star schema."""

import os
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from openpyxl import load_workbook

from energia_ar.analytics.monthly_balance import load_monthly_balance_analytics
from energia_ar.config import DatabaseSettings
from energia_ar.database import create_connection
from energia_ar.orchestration.monthly_balance import run_monthly_balance_pipeline
from tests.unit.test_monthly_balance import create_balance_file, set_formula_cache


@pytest.fixture
def isolated_settings() -> DatabaseSettings:
    name = os.getenv("MONTHLY_BALANCE_TEST_DATABASE")
    if not name:
        pytest.skip("Set MONTHLY_BALANCE_TEST_DATABASE for the disposable database.")
    settings = DatabaseSettings.from_env()
    if settings.database != name or not name.endswith("_test"):
        pytest.fail("Monthly Analytics tests require an isolated *_test database.")
    return settings


@pytest.mark.integration
def test_loads_months_metrics_facts_and_is_idempotent(
    isolated_settings: DatabaseSettings, tmp_path: Path
) -> None:
    path = tmp_path / "analytics_balance.xlsx"
    create_balance_file(path)
    run_monthly_balance_pipeline(isolated_settings, path)
    with create_connection(isolated_settings) as connection:
        first = load_monthly_balance_analytics(connection)
    assert first.fact_records == first.core_records
    assert first.fact_records >= 22
    with create_connection(isolated_settings) as connection:
        second = load_monthly_balance_analytics(connection)
    assert (second.months_affected, second.metrics_affected, second.facts_affected) == (0, 0, 0)

    with create_connection(isolated_settings) as connection, connection.cursor() as cursor:
        cursor.execute(
            "SELECT month_key FROM analytics.dim_monthly_balance_month "
            "WHERE month_key IN (202301, 202302) ORDER BY month_key"
        )
        assert cursor.fetchall() == [(202301,), (202302,)]
        cursor.execute(
            """
            SELECT count(*), count(*) FILTER (WHERE m.metric_name LIKE 'TOTAL%')
            FROM analytics.fact_monthly_balance f
            JOIN analytics.dim_monthly_balance_metric m USING(metric_key)
            WHERE f.month_key IN (202301, 202302)
            """
        )
        assert cursor.fetchone() == (22, 0)
        cursor.execute(
            """
            SELECT count(*)
            FROM analytics.fact_monthly_balance f
            JOIN core.monthly_balance_values c
              ON c.balance_value_id = f.core_balance_value_id
            WHERE f.value_gwh IS DISTINCT FROM c.value_gwh
            """
        )
        assert cursor.fetchone() == (0,)


@pytest.mark.integration
def test_corrected_version_updates_only_changed_fact_values(
    isolated_settings: DatabaseSettings, tmp_path: Path
) -> None:
    path = tmp_path / "analytics_correction.xlsx"
    create_balance_file(path)
    run_monthly_balance_pipeline(isolated_settings, path)
    with create_connection(isolated_settings) as connection:
        load_monthly_balance_analytics(connection)

    workbook = load_workbook(path)
    sheet = workbook.active
    assert sheet is not None
    sheet["C5"] = 3
    sheet["C12"] = 2
    workbook.save(path)
    workbook.close()
    set_formula_cache(path, {"C11": "6", "C17": "6", "D11": "6", "D17": "6"})
    run_monthly_balance_pipeline(isolated_settings, path)
    with create_connection(isolated_settings) as connection:
        updated = load_monthly_balance_analytics(connection)
    assert updated.facts_affected == 2
    with create_connection(isolated_settings) as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT m.balance_side, f.value_gwh
            FROM analytics.fact_monthly_balance f
            JOIN analytics.dim_monthly_balance_metric m USING(metric_key)
            WHERE f.month_key = 202301
              AND m.metric_name IN ('Distribuidor', 'Térmica')
            ORDER BY m.balance_side
            """
        )
        assert cursor.fetchall() == [("DEMANDA", Decimal("3")), ("OFERTA", Decimal("2"))]


@pytest.mark.integration
def test_missing_core_data_fails_without_creating_analytics_rows(
    isolated_settings: DatabaseSettings,
) -> None:
    # The caller may run this check on an already populated disposable DB;
    # a transaction-local rollback makes the empty-Core scenario independent.
    with create_connection(isolated_settings) as connection, connection.cursor() as cursor:
        cursor.execute("SAVEPOINT empty_core_check")
        cursor.execute("DELETE FROM analytics.fact_monthly_balance")
        cursor.execute("DELETE FROM core.monthly_balance_values")
        with pytest.raises(ValueError, match="Run the Core pipeline first"):
            load_monthly_balance_analytics(connection)
        cursor.execute("ROLLBACK TO SAVEPOINT empty_core_check")


@pytest.mark.integration
def test_fact_write_error_rolls_back_new_month_dimensions(
    isolated_settings: DatabaseSettings, tmp_path: Path
) -> None:
    year = 4000 + uuid4().int % 4000
    path = tmp_path / "rollback_balance.xlsx"
    create_balance_file(path)
    workbook = load_workbook(path)
    sheet = workbook.active
    assert sheet is not None
    sheet["C4"] = datetime(year, 1, 1)
    sheet["D4"] = datetime(year, 2, 1)
    workbook.save(path)
    workbook.close()
    set_formula_cache(path, {"C11": "5", "C17": "5", "D11": "6", "D17": "6"})
    ingestion = run_monthly_balance_pipeline(isolated_settings, path).ingestion

    with create_connection(isolated_settings) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM analytics.fact_monthly_balance")
        before = cursor.fetchone()
        assert before is not None
        cursor.execute(
            "ALTER TABLE analytics.fact_monthly_balance "
            "ADD CONSTRAINT ck_test_reject_positive CHECK (value_gwh < 0) NOT VALID"
        )
    try:
        with (
            pytest.raises(psycopg.errors.CheckViolation),
            create_connection(isolated_settings) as connection,
        ):
            load_monthly_balance_analytics(connection)
    finally:
        with create_connection(isolated_settings) as connection, connection.cursor() as cursor:
            cursor.execute(
                "ALTER TABLE analytics.fact_monthly_balance DROP CONSTRAINT ck_test_reject_positive"
            )
            cursor.execute(
                "SELECT count(*) FROM analytics.dim_monthly_balance_month WHERE year = %s",
                (year,),
            )
            assert cursor.fetchone() == (0,)
            cursor.execute("SELECT count(*) FROM analytics.fact_monthly_balance")
            assert cursor.fetchone() == before
            cursor.execute(
                "DELETE FROM core.monthly_balance_values WHERE period_month IN (%s, %s)",
                (date(year, 1, 1), date(year, 2, 1)),
            )
            cursor.execute(
                "DELETE FROM staging.monthly_balance_values WHERE run_id = %s",
                (ingestion.run_id,),
            )
            cursor.execute(
                "DELETE FROM metadata.ingestion_runs WHERE run_id = %s",
                (ingestion.run_id,),
            )
            cursor.execute(
                "DELETE FROM metadata.source_files WHERE file_id = %s",
                (ingestion.file_id,),
            )
