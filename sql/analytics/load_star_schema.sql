-- Script: load_star_schema
-- Description: Idempotently populate the analytics star schema from core.
--
-- Tables populated:
--   - analytics.dim_hour
--   - analytics.dim_date
--   - analytics.dim_province
--   - analytics.fact_hourly_demand
--
-- Tables are never dropped or recreated so permissions granted to
-- energia_ar_readonly remain intact.

-- Run with psql --single-transaction (or inside a caller transaction) for atomicity.

-- 1. Hour dimension (1 to 24 with time-of-day bands).
INSERT INTO analytics.dim_hour (
    hour_key,
    reporting_hour,
    hour_label,
    time_band
)
SELECT
    h::SMALLINT AS hour_key,
    h::SMALLINT AS reporting_hour,
    LPAD(h::TEXT, 2, '0') || ':00' AS hour_label,
    CASE
        WHEN h BETWEEN 1 AND 6 THEN 'Madrugada'
        WHEN h BETWEEN 7 AND 12 THEN 'Mañana'
        WHEN h BETWEEN 13 AND 18 THEN 'Tarde'
        ELSE 'Noche'
    END AS time_band
FROM generate_series(1, 24) AS h
ON CONFLICT (hour_key) DO UPDATE
SET
    reporting_hour = EXCLUDED.reporting_hour,
    hour_label = EXCLUDED.hour_label,
    time_band = EXCLUDED.time_band;

-- 2. Date dimension derived from distinct reporting dates in core.
INSERT INTO analytics.dim_date (
    date_key,
    full_date,
    year,
    quarter,
    month,
    month_name,
    day,
    day_of_week,
    day_name,
    is_weekend,
    season
)
SELECT
    TO_CHAR(d.reporting_date, 'YYYYMMDD')::INTEGER AS date_key,
    d.reporting_date AS full_date,
    EXTRACT(YEAR FROM d.reporting_date)::SMALLINT AS year,
    EXTRACT(QUARTER FROM d.reporting_date)::SMALLINT AS quarter,
    EXTRACT(MONTH FROM d.reporting_date)::SMALLINT AS month,
    CASE EXTRACT(MONTH FROM d.reporting_date)::SMALLINT
        WHEN 1 THEN 'Enero'
        WHEN 2 THEN 'Febrero'
        WHEN 3 THEN 'Marzo'
        WHEN 4 THEN 'Abril'
        WHEN 5 THEN 'Mayo'
        WHEN 6 THEN 'Junio'
        WHEN 7 THEN 'Julio'
        WHEN 8 THEN 'Agosto'
        WHEN 9 THEN 'Septiembre'
        WHEN 10 THEN 'Octubre'
        WHEN 11 THEN 'Noviembre'
        WHEN 12 THEN 'Diciembre'
    END AS month_name,
    EXTRACT(DAY FROM d.reporting_date)::SMALLINT AS day,
    EXTRACT(ISODOW FROM d.reporting_date)::SMALLINT AS day_of_week,
    CASE EXTRACT(ISODOW FROM d.reporting_date)::SMALLINT
        WHEN 1 THEN 'Lunes'
        WHEN 2 THEN 'Martes'
        WHEN 3 THEN 'Miércoles'
        WHEN 4 THEN 'Jueves'
        WHEN 5 THEN 'Viernes'
        WHEN 6 THEN 'Sábado'
        WHEN 7 THEN 'Domingo'
    END AS day_name,
    EXTRACT(ISODOW FROM d.reporting_date) IN (6, 7) AS is_weekend,
    CASE
        WHEN EXTRACT(MONTH FROM d.reporting_date)::SMALLINT IN (12, 1, 2) THEN 'Verano'
        WHEN EXTRACT(MONTH FROM d.reporting_date)::SMALLINT IN (3, 4, 5) THEN 'Otoño'
        WHEN EXTRACT(MONTH FROM d.reporting_date)::SMALLINT IN (6, 7, 8) THEN 'Invierno'
        ELSE 'Primavera'
    END AS season
FROM (
    SELECT DISTINCT reporting_date
    FROM core.hourly_demand
) AS d
ON CONFLICT (date_key) DO UPDATE
SET
    full_date = EXCLUDED.full_date,
    year = EXCLUDED.year,
    quarter = EXCLUDED.quarter,
    month = EXCLUDED.month,
    month_name = EXCLUDED.month_name,
    day = EXCLUDED.day,
    day_of_week = EXCLUDED.day_of_week,
    day_name = EXCLUDED.day_name,
    is_weekend = EXCLUDED.is_weekend,
    season = EXCLUDED.season;

-- 3. Denormalized province dimension (Georef + CAMMESA alias).
INSERT INTO analytics.dim_province (
    province_key,
    province_code,
    province_name,
    cammesa_name
)
SELECT
    p.province_id AS province_key,
    p.province_code,
    p.province_name,
    ca.source_province_name AS cammesa_name
FROM core.provinces AS p
LEFT JOIN (
    SELECT
        pa.province_code,
        pa.source_province_name
    FROM core.province_aliases AS pa
    JOIN metadata.data_sources AS ds
        ON ds.source_id = pa.source_id
    WHERE ds.source_code = 'CAMMESA'
) AS ca
    ON ca.province_code = p.province_code
ON CONFLICT (province_key) DO UPDATE
SET
    province_code = EXCLUDED.province_code,
    province_name = EXCLUDED.province_name,
    cammesa_name = EXCLUDED.cammesa_name;

-- 4. Hourly demand fact table (full refresh inside transaction).
TRUNCATE TABLE analytics.fact_hourly_demand;

INSERT INTO analytics.fact_hourly_demand (
    date_key,
    hour_key,
    province_key,
    demand_mwh
)
SELECT
    TO_CHAR(chd.reporting_date, 'YYYYMMDD')::INTEGER AS date_key,
    chd.reporting_hour AS hour_key,
    chd.province_id AS province_key,
    chd.demand_mwh
FROM core.hourly_demand AS chd;
