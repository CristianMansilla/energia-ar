"""Bulk-load validated CAMMESA hourly demand records into PostgreSQL."""

from collections.abc import Iterable

import psycopg
from psycopg.rows import TupleRow

from energia_ar.ingestion.cammesa.hourly_demand import HourlyDemandRecord


def load_hourly_demand(
    connection: psycopg.Connection[TupleRow],
    run_id: int,
    records: Iterable[HourlyDemandRecord],
) -> int:
    """Stream hourly demand records into the staging table using COPY.

    Transaction management is delegated to the caller.

    Args:
        connection: Active PostgreSQL connection.
        run_id: Identifier of the ingestion execution.
        records: Iterable of validated hourly demand records.

    Returns:
        Number of records written to the staging table.

    Raises:
        ValueError: If the ingestion run identifier is invalid.
        psycopg.Error: If PostgreSQL rejects the bulk load.
    """
    if run_id <= 0:
        raise ValueError("Ingestion run ID must be positive.")

    rows_loaded = 0

    with (
        connection.cursor() as cursor,
        cursor.copy(
            """
            COPY staging.hourly_demand (
                run_id,
                source_row_number,
                reporting_date,
                reporting_hour,
                province_name,
                demand_mwh
            )
            FROM STDIN
            """
        ) as copy,
    ):
        for record in records:
            copy.write_row(
                (
                    run_id,
                    record.source_row_number,
                    record.reporting_date,
                    record.reporting_hour,
                    record.province_name,
                    record.demand_mwh,
                )
            )

            rows_loaded += 1

    return rows_loaded
