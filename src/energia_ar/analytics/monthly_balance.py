"""Load the independent CAMMESA monthly balance star from normalized Core."""

from dataclasses import dataclass

import psycopg
from psycopg.rows import TupleRow


@dataclass(frozen=True, slots=True)
class MonthlyBalanceAnalyticsResult:
    """Rows inserted or changed during one analytical load."""

    core_records: int
    months_affected: int
    metrics_affected: int
    facts_affected: int
    fact_records: int


def load_monthly_balance_analytics(
    connection: psycopg.Connection[TupleRow],
) -> MonthlyBalanceAnalyticsResult:
    """Populate monthly dimensions and facts atomically, then reconcile with Core."""
    with connection.transaction(), connection.cursor() as cursor:
        cursor.execute(
            """
            LOCK TABLE analytics.dim_monthly_balance_month,
                       analytics.dim_monthly_balance_metric,
                       analytics.fact_monthly_balance
            IN SHARE ROW EXCLUSIVE MODE
            """
        )
        cursor.execute("SELECT count(*) FROM core.monthly_balance_values")
        row = cursor.fetchone()
        assert row is not None
        core_records = int(row[0])
        if core_records == 0:
            raise ValueError("No monthly balance Core records found. Run the Core pipeline first.")

        cursor.execute(
            """
            INSERT INTO analytics.dim_monthly_balance_month
                (month_key, month_start, year, month, quarter)
            SELECT DISTINCT
                EXTRACT(YEAR FROM period_month)::int * 100
                    + EXTRACT(MONTH FROM period_month)::int,
                period_month,
                EXTRACT(YEAR FROM period_month)::smallint,
                EXTRACT(MONTH FROM period_month)::smallint,
                EXTRACT(QUARTER FROM period_month)::smallint
            FROM core.monthly_balance_values
            ON CONFLICT (month_key) DO NOTHING
            """
        )
        months_affected = cursor.rowcount

        cursor.execute(
            """
            INSERT INTO analytics.dim_monthly_balance_metric
                (metric_key, balance_side, metric_name, unit_code)
            SELECT metric_id, balance_side, metric_name, unit_code
            FROM core.monthly_balance_metrics
            ON CONFLICT (metric_key) DO UPDATE
            SET balance_side = EXCLUDED.balance_side,
                metric_name = EXCLUDED.metric_name,
                unit_code = EXCLUDED.unit_code
            WHERE (analytics.dim_monthly_balance_metric.balance_side,
                   analytics.dim_monthly_balance_metric.metric_name,
                   analytics.dim_monthly_balance_metric.unit_code)
                IS DISTINCT FROM
                  (EXCLUDED.balance_side, EXCLUDED.metric_name, EXCLUDED.unit_code)
            """
        )
        metrics_affected = cursor.rowcount

        cursor.execute(
            """
            INSERT INTO analytics.fact_monthly_balance
                (month_key, metric_key, value_gwh, core_balance_value_id)
            SELECT EXTRACT(YEAR FROM period_month)::int * 100
                     + EXTRACT(MONTH FROM period_month)::int,
                   metric_id, value_gwh, balance_value_id
            FROM core.monthly_balance_values
            ON CONFLICT (month_key, metric_key) DO UPDATE
            SET value_gwh = EXCLUDED.value_gwh,
                core_balance_value_id = EXCLUDED.core_balance_value_id,
                updated_at = CURRENT_TIMESTAMP
            WHERE analytics.fact_monthly_balance.value_gwh
                    IS DISTINCT FROM EXCLUDED.value_gwh
               OR analytics.fact_monthly_balance.core_balance_value_id
                    IS DISTINCT FROM EXCLUDED.core_balance_value_id
            """
        )
        facts_affected = cursor.rowcount

        cursor.execute("SELECT count(*) FROM analytics.fact_monthly_balance")
        row = cursor.fetchone()
        assert row is not None
        fact_records = int(row[0])
        if fact_records != core_records:
            raise ValueError("Monthly balance Core and Analytics row counts differ.")

        cursor.execute(
            """
            SELECT count(*)
            FROM core.monthly_balance_values c
            LEFT JOIN analytics.fact_monthly_balance f
              ON f.month_key = EXTRACT(YEAR FROM c.period_month)::int * 100
                                + EXTRACT(MONTH FROM c.period_month)::int
             AND f.metric_key = c.metric_id
            WHERE f.core_balance_value_id IS DISTINCT FROM c.balance_value_id
               OR f.value_gwh IS DISTINCT FROM c.value_gwh
            """
        )
        row = cursor.fetchone()
        assert row is not None
        if int(row[0]) != 0:
            raise ValueError("Monthly balance Core and Analytics values or lineage differ.")

        return MonthlyBalanceAnalyticsResult(
            core_records,
            months_affected,
            metrics_affected,
            facts_affected,
            fact_records,
        )
