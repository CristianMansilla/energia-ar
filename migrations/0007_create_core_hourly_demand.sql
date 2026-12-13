-- Migration: 0007_create_core_hourly_demand
-- Description: Create geographic mappings and normalized hourly demand.

CREATE TABLE IF NOT EXISTS core.province_aliases (
    province_alias_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    source_id BIGINT NOT NULL
        REFERENCES metadata.data_sources(source_id),

    source_province_name TEXT NOT NULL,

    province_code VARCHAR(10) NOT NULL
        REFERENCES core.provinces(province_code),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT ck_province_alias_name_not_blank
        CHECK (BTRIM(source_province_name) <> ''),

    CONSTRAINT uq_province_alias_source_name
        UNIQUE (source_id, source_province_name)
);

CREATE INDEX IF NOT EXISTS idx_province_aliases_province_code
    ON core.province_aliases(province_code);

CREATE TABLE IF NOT EXISTS core.hourly_demand (
    hourly_demand_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    province_id SMALLINT NOT NULL
        REFERENCES core.provinces(province_id),

    reporting_date DATE NOT NULL,

    reporting_hour SMALLINT NOT NULL,

    demand_mwh NUMERIC NOT NULL,

    staging_id BIGINT NOT NULL
        REFERENCES staging.hourly_demand(staging_id),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT ck_core_hourly_demand_hour
        CHECK (reporting_hour BETWEEN 1 AND 24),

    CONSTRAINT ck_core_hourly_demand_mwh
        CHECK (
            demand_mwh >= 0
            AND demand_mwh < 'Infinity'::NUMERIC
        ),

    CONSTRAINT uq_core_hourly_demand_observation
        UNIQUE (
            province_id,
            reporting_date,
            reporting_hour
        ),

    CONSTRAINT uq_core_hourly_demand_staging
        UNIQUE (staging_id)
);

CREATE INDEX IF NOT EXISTS idx_core_hourly_demand_date
    ON core.hourly_demand(reporting_date);

COMMENT ON TABLE core.province_aliases IS
    'Explicit mappings between external geographic names and canonical provinces.';

COMMENT ON COLUMN core.province_aliases.source_id IS
    'External data provider that uses the original geographic name.';

COMMENT ON COLUMN core.province_aliases.source_province_name IS
    'Original geographic name reported by the external source.';

COMMENT ON COLUMN core.province_aliases.province_code IS
    'Canonical geographic code used to resolve the corresponding province.';

COMMENT ON TABLE core.hourly_demand IS
    'Normalized hourly electricity demand observations by province.';

COMMENT ON COLUMN core.hourly_demand.province_id IS
    'Internal identifier of the canonical province.';

COMMENT ON COLUMN core.hourly_demand.reporting_hour IS
    'Original CAMMESA reporting hour, ranging from 1 to 24.';

COMMENT ON COLUMN core.hourly_demand.demand_mwh IS
    'Hourly electricity demand in megawatt-hours.';

COMMENT ON COLUMN core.hourly_demand.staging_id IS
    'Source staging record associated with the current observation.';

COMMENT ON COLUMN core.hourly_demand.updated_at IS
    'Timestamp of the most recent observation update.';