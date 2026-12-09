-- Migration: 0005_create_staging_hourly_demand
-- Description: Create the staging table for CAMMESA hourly demand.

CREATE TABLE IF NOT EXISTS staging.hourly_demand (
    staging_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    run_id BIGINT NOT NULL
        REFERENCES metadata.ingestion_runs(run_id),

    source_row_number INTEGER NOT NULL,

    reporting_date DATE NOT NULL,

    reporting_hour SMALLINT NOT NULL,

    province_name TEXT NOT NULL,

    demand_mwh NUMERIC NOT NULL,

    loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT ck_staging_hourly_demand_source_row
        CHECK (source_row_number > 0),

    CONSTRAINT ck_staging_hourly_demand_hour
        CHECK (reporting_hour BETWEEN 1 AND 24),

    CONSTRAINT ck_staging_hourly_demand_province
        CHECK (BTRIM(province_name) <> ''),

    CONSTRAINT ck_staging_hourly_demand_mwh
        CHECK (
            demand_mwh >= 0
            AND demand_mwh < 'Infinity'::NUMERIC
        ),

    CONSTRAINT uq_staging_hourly_demand_record
        UNIQUE (
            run_id,
            reporting_date,
            reporting_hour,
            province_name
        )
);

COMMENT ON TABLE staging.hourly_demand IS
    'Intermediate validated hourly electricity demand records from CAMMESA.';

COMMENT ON COLUMN staging.hourly_demand.reporting_hour IS
    'Original CAMMESA reporting hour, ranging from 1 to 24.';

COMMENT ON COLUMN staging.hourly_demand.province_name IS
    'Original province name reported by the source dataset.';

COMMENT ON COLUMN staging.hourly_demand.source_row_number IS
    'Physical row number in the original Excel worksheet.';

COMMENT ON COLUMN staging.hourly_demand.demand_mwh IS
    'Hourly electricity demand in megawatt-hours (MWh), as reported by CAMMESA.';