"""Transform CAMMESA hourly demand into the normalized core model."""

from dataclasses import dataclass
from typing import Final

import psycopg
from psycopg.rows import TupleRow

SOURCE_CODE: Final[str] = "CAMMESA"
PIPELINE_NAME: Final[str] = "cammesa_hourly_demand"


@dataclass(frozen=True, slots=True)
class HourlyDemandTransformationResult:
    """Summary of a normalized hourly demand transformation."""

    source_records: int
    selected_records: int
    rows_affected: int
    rows_unchanged: int


def transform_hourly_demand(
    connection: psycopg.Connection[TupleRow],
) -> HourlyDemandTransformationResult:
    """Normalize successful CAMMESA hourly demand observations."""

    with connection.transaction(), connection.cursor() as cursor:
        cursor.execute(
            """
            LOCK TABLE core.hourly_demand
            IN SHARE ROW EXCLUSIVE MODE
            """
        )

        cursor.execute(
            """
            CREATE TEMP TABLE hourly_demand_candidates
            ON COMMIT DROP
            AS
            SELECT
                d.staging_id,
                d.reporting_date,
                d.reporting_hour,
                d.demand_mwh,
                d.province_name,
                p.province_id,
                r.finished_at,
                r.run_id
            FROM staging.hourly_demand d
            JOIN metadata.ingestion_runs r
                ON r.run_id = d.run_id
            JOIN metadata.source_files f
                ON f.file_id = r.file_id
            JOIN metadata.data_sources s
                ON s.source_id = f.source_id
            LEFT JOIN core.province_aliases a
                ON a.source_id = s.source_id
                AND a.source_province_name = d.province_name
            LEFT JOIN core.provinces p
                ON p.province_code = a.province_code
            WHERE s.source_code = %s
                AND r.pipeline_name = %s
                AND r.status = 'SUCCESS'
            """,
            (SOURCE_CODE, PIPELINE_NAME),
        )

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM hourly_demand_candidates
            """
        )

        result = cursor.fetchone()

        assert result is not None

        source_records = int(result[0])

        if source_records == 0:
            raise ValueError("No successful CAMMESA hourly demand records found.")

        cursor.execute(
            """
            SELECT DISTINCT province_name
            FROM hourly_demand_candidates
            WHERE province_id IS NULL
            ORDER BY province_name
            """
        )

        unmatched_provinces = [str(row[0]) for row in cursor.fetchall()]

        if unmatched_provinces:
            raise ValueError("Unmapped CAMMESA provinces: " + ", ".join(unmatched_provinces))

        cursor.execute(
            """
            SELECT
                run_id,
                province_id,
                reporting_date,
                reporting_hour
            FROM hourly_demand_candidates
            GROUP BY
                run_id,
                province_id,
                reporting_date,
                reporting_hour
            HAVING COUNT(*) > 1
            LIMIT 1
            """
        )

        if cursor.fetchone() is not None:
            raise ValueError(
                "Multiple source records resolve to the same "
                "province, date and hour within an ingestion run."
            )

        cursor.execute(
            """
            CREATE TEMP TABLE hourly_demand_selected
            ON COMMIT DROP
            AS
            SELECT DISTINCT ON (
                province_id,
                reporting_date,
                reporting_hour
            )
                province_id,
                reporting_date,
                reporting_hour,
                demand_mwh,
                staging_id
            FROM hourly_demand_candidates
            ORDER BY
                province_id,
                reporting_date,
                reporting_hour,
                finished_at DESC,
                run_id DESC,
                staging_id DESC
            """
        )

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM hourly_demand_selected
            """
        )

        result = cursor.fetchone()

        assert result is not None

        selected_records = int(result[0])

        cursor.execute(
            """
            INSERT INTO core.hourly_demand (
                province_id,
                reporting_date,
                reporting_hour,
                demand_mwh,
                staging_id
            )
            SELECT
                province_id,
                reporting_date,
                reporting_hour,
                demand_mwh,
                staging_id
            FROM hourly_demand_selected
            ON CONFLICT (
                province_id,
                reporting_date,
                reporting_hour
            )
            DO UPDATE SET
                demand_mwh = EXCLUDED.demand_mwh,
                staging_id = EXCLUDED.staging_id,
                updated_at = CURRENT_TIMESTAMP
            WHERE
                core.hourly_demand.demand_mwh
                    IS DISTINCT FROM EXCLUDED.demand_mwh
                OR core.hourly_demand.staging_id
                    IS DISTINCT FROM EXCLUDED.staging_id
            """
        )

        rows_affected = cursor.rowcount

        cursor.execute("DROP TABLE hourly_demand_selected")

        cursor.execute("DROP TABLE hourly_demand_candidates")

        return HourlyDemandTransformationResult(
            source_records=source_records,
            selected_records=selected_records,
            rows_affected=rows_affected,
            rows_unchanged=selected_records - rows_affected,
        )
