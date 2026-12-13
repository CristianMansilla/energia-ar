"""Bulk load validated CAMMESA monthly balance source cells."""

from collections.abc import Iterable

import psycopg
from psycopg.rows import TupleRow

from energia_ar.ingestion.cammesa.monthly_balance import UNIT, MonthlyBalanceRecord


def load_monthly_balance(
    connection: psycopg.Connection[TupleRow],
    run_id: int,
    records: Iterable[MonthlyBalanceRecord],
) -> int:
    """Load source cells in the caller's transaction and return the row count."""
    loaded = 0
    with (
        connection.cursor() as cursor,
        cursor.copy(
            """
            COPY staging.monthly_balance_values (
                run_id, source_row_number, source_column_number, balance_side,
                metric_name, period_month, unit_code, value_gwh, is_total, source_formula
            ) FROM STDIN
        """
        ) as copy,
    ):
        for record in records:
            copy.write_row(
                (
                    run_id,
                    record.source_row_number,
                    record.source_column_number,
                    record.balance_side,
                    record.metric_name,
                    record.period_month,
                    UNIT,
                    record.value_gwh,
                    record.is_total,
                    record.source_formula,
                )
            )
            loaded += 1
    return loaded
