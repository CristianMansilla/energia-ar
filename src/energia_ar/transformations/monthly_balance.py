"""Normalize successful CAMMESA monthly balance component observations."""

from dataclasses import dataclass

import psycopg
from psycopg.rows import TupleRow

PIPELINE_NAME = "cammesa_monthly_balance"


@dataclass(frozen=True, slots=True)
class MonthlyBalanceTransformationResult:
    """Summary of monthly balance Core normalization."""

    source_records: int
    selected_records: int
    rows_affected: int
    rows_unchanged: int


def transform_monthly_balance(
    connection: psycopg.Connection[TupleRow],
) -> MonthlyBalanceTransformationResult:
    """Select latest successful component cells and upsert Core observations."""
    with connection.transaction(), connection.cursor() as cursor:
        cursor.execute("LOCK TABLE core.monthly_balance_values IN SHARE ROW EXCLUSIVE MODE")
        cursor.execute(
            """
            CREATE TEMP TABLE monthly_balance_candidates ON COMMIT DROP AS
            SELECT v.staging_id, v.run_id, v.balance_side, v.metric_name,
                   v.period_month, v.unit_code, v.value_gwh, r.finished_at
            FROM staging.monthly_balance_values v
            JOIN metadata.ingestion_runs r ON r.run_id = v.run_id
            JOIN metadata.source_files f ON f.file_id = r.file_id
            JOIN metadata.data_sources s ON s.source_id = f.source_id
            WHERE s.source_code = 'CAMMESA'
              AND r.pipeline_name = %s
              AND r.status = 'SUCCESS'
              AND NOT v.is_total
            """,
            (PIPELINE_NAME,),
        )
        cursor.execute("SELECT count(*) FROM monthly_balance_candidates")
        row = cursor.fetchone()
        assert row is not None
        source_records = int(row[0])
        if source_records == 0:
            raise ValueError("No successful CAMMESA monthly balance components found.")

        cursor.execute(
            """
            SELECT run_id, balance_side, metric_name, period_month
            FROM monthly_balance_candidates
            GROUP BY run_id, balance_side, metric_name, period_month
            HAVING count(*) > 1 LIMIT 1
            """
        )
        if cursor.fetchone() is not None:
            raise ValueError("Duplicate monthly balance metric and period in one ingestion run.")

        cursor.execute(
            """
            INSERT INTO core.monthly_balance_metrics (balance_side, metric_name, unit_code)
            SELECT DISTINCT balance_side, metric_name, unit_code
            FROM monthly_balance_candidates
            ON CONFLICT (balance_side, metric_name) DO NOTHING
            """
        )
        cursor.execute(
            """
            CREATE TEMP TABLE monthly_balance_selected ON COMMIT DROP AS
            SELECT DISTINCT ON (m.metric_id, c.period_month)
                   m.metric_id, c.period_month, c.value_gwh, c.staging_id
            FROM monthly_balance_candidates c
            JOIN core.monthly_balance_metrics m
              ON m.balance_side = c.balance_side AND m.metric_name = c.metric_name
             AND m.unit_code = c.unit_code
            ORDER BY m.metric_id, c.period_month,
                     c.finished_at DESC, c.run_id DESC, c.staging_id DESC
            """
        )
        cursor.execute("SELECT count(*) FROM monthly_balance_selected")
        row = cursor.fetchone()
        assert row is not None
        selected_records = int(row[0])
        cursor.execute(
            """
            INSERT INTO core.monthly_balance_values
                (metric_id, period_month, value_gwh, staging_id)
            SELECT metric_id, period_month, value_gwh, staging_id
            FROM monthly_balance_selected
            ON CONFLICT (metric_id, period_month)
            DO UPDATE SET value_gwh = EXCLUDED.value_gwh,
                          staging_id = EXCLUDED.staging_id,
                          updated_at = CURRENT_TIMESTAMP
            WHERE core.monthly_balance_values.value_gwh IS DISTINCT FROM EXCLUDED.value_gwh
               OR core.monthly_balance_values.staging_id IS DISTINCT FROM EXCLUDED.staging_id
            """
        )
        rows_affected = cursor.rowcount
        cursor.execute("DROP TABLE monthly_balance_selected")
        cursor.execute("DROP TABLE monthly_balance_candidates")
        return MonthlyBalanceTransformationResult(
            source_records, selected_records, rows_affected, selected_records - rows_affected
        )
