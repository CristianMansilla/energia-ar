-- Migration: 0008_create_analytics_star_schema
-- Description: Create the analytical star schema tables in the analytics schema.

CREATE TABLE IF NOT EXISTS analytics.dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date DATE NOT NULL UNIQUE,
    year SMALLINT NOT NULL,
    quarter SMALLINT NOT NULL,
    month SMALLINT NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    day SMALLINT NOT NULL,
    day_of_week SMALLINT NOT NULL,
    day_name VARCHAR(20) NOT NULL,
    is_weekend BOOLEAN NOT NULL,
    season VARCHAR(15) NOT NULL,

    CONSTRAINT ck_dim_date_key_positive
        CHECK (date_key > 0),

    CONSTRAINT ck_dim_date_quarter
        CHECK (quarter BETWEEN 1 AND 4),

    CONSTRAINT ck_dim_date_month
        CHECK (month BETWEEN 1 AND 12),

    CONSTRAINT ck_dim_date_month_name_not_blank
        CHECK (BTRIM(month_name) <> ''),

    CONSTRAINT ck_dim_date_day
        CHECK (day BETWEEN 1 AND 31),

    CONSTRAINT ck_dim_date_day_of_week
        CHECK (day_of_week BETWEEN 1 AND 7),

    CONSTRAINT ck_dim_date_day_name_not_blank
        CHECK (BTRIM(day_name) <> ''),

    CONSTRAINT ck_dim_date_season
        CHECK (season IN ('Verano', 'Otoño', 'Invierno', 'Primavera'))
);

CREATE INDEX IF NOT EXISTS idx_dim_date_year_month
    ON analytics.dim_date(year, month);

COMMENT ON TABLE analytics.dim_date IS
    'Date dimension with precalculated calendar and seasonal attributes.';

COMMENT ON COLUMN analytics.dim_date.date_key IS
    'Surrogate integer key in YYYYMMDD format.';

COMMENT ON COLUMN analytics.dim_date.season IS
    'Southern Hemisphere season: Verano (Dec-Feb), Otoño (Mar-May), Invierno (Jun-Aug), Primavera (Sep-Nov).';


CREATE TABLE IF NOT EXISTS analytics.dim_hour (
    hour_key SMALLINT PRIMARY KEY,
    reporting_hour SMALLINT NOT NULL UNIQUE,
    hour_label VARCHAR(5) NOT NULL UNIQUE,
    time_band VARCHAR(20) NOT NULL,

    CONSTRAINT ck_dim_hour_key
        CHECK (hour_key BETWEEN 1 AND 24),

    CONSTRAINT ck_dim_hour_reporting_hour
        CHECK (reporting_hour BETWEEN 1 AND 24),

    CONSTRAINT ck_dim_hour_label_not_blank
        CHECK (BTRIM(hour_label) <> ''),

    CONSTRAINT ck_dim_hour_time_band_not_blank
        CHECK (BTRIM(time_band) <> '')
);

COMMENT ON TABLE analytics.dim_hour IS
    'Hour-of-day dimension (1 to 24) grouped into time bands.';

COMMENT ON COLUMN analytics.dim_hour.reporting_hour IS
    'Original CAMMESA reporting hour, ranging from 1 to 24.';

COMMENT ON COLUMN analytics.dim_hour.time_band IS
    'Time-of-day band (e.g., Madrugada, Mañana, Tarde, Noche).';


CREATE TABLE IF NOT EXISTS analytics.dim_province (
    province_key SMALLINT PRIMARY KEY,
    province_code VARCHAR(10) NOT NULL UNIQUE,
    province_name VARCHAR(100) NOT NULL UNIQUE,
    cammesa_name VARCHAR(100),

    CONSTRAINT ck_dim_province_code_not_blank
        CHECK (BTRIM(province_code) <> ''),

    CONSTRAINT ck_dim_province_name_not_blank
        CHECK (BTRIM(province_name) <> ''),

    CONSTRAINT ck_dim_province_cammesa_name_not_blank
        CHECK (cammesa_name IS NULL OR BTRIM(cammesa_name) <> '')
);

COMMENT ON TABLE analytics.dim_province IS
    'Denormalized province dimension combining official Georef names and CAMMESA source names.';

COMMENT ON COLUMN analytics.dim_province.province_key IS
    'Province key aligned with core.provinces.province_id.';

COMMENT ON COLUMN analytics.dim_province.province_name IS
    'Official jurisdiction name from Georef.';

COMMENT ON COLUMN analytics.dim_province.cammesa_name IS
    'Original province name reported by CAMMESA, when applicable.';


CREATE TABLE IF NOT EXISTS analytics.fact_hourly_demand (
    date_key INTEGER NOT NULL
        REFERENCES analytics.dim_date(date_key),
    hour_key SMALLINT NOT NULL
        REFERENCES analytics.dim_hour(hour_key),
    province_key SMALLINT NOT NULL
        REFERENCES analytics.dim_province(province_key),
    demand_mwh NUMERIC NOT NULL,

    PRIMARY KEY (date_key, hour_key, province_key),

    CONSTRAINT ck_fact_hourly_demand_mwh
        CHECK (
            demand_mwh >= 0
            AND demand_mwh < 'Infinity'::NUMERIC
        )
);

CREATE INDEX IF NOT EXISTS idx_fact_hourly_demand_province_key
    ON analytics.fact_hourly_demand(province_key);

CREATE INDEX IF NOT EXISTS idx_fact_hourly_demand_hour_key
    ON analytics.fact_hourly_demand(hour_key);

COMMENT ON TABLE analytics.fact_hourly_demand IS
    'Hourly electricity demand fact table at province, date, and hour grain.';

COMMENT ON COLUMN analytics.fact_hourly_demand.demand_mwh IS
    'Hourly electricity demand in megawatt-hours (MWh).';
