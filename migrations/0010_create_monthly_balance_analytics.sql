-- Separate monthly star: no change to the daily/hourly Analytics tables.

CREATE TABLE analytics.dim_monthly_balance_month (
    month_key INTEGER PRIMARY KEY,
    month_start DATE NOT NULL UNIQUE,
    year SMALLINT NOT NULL,
    month SMALLINT NOT NULL CHECK (month BETWEEN 1 AND 12),
    quarter SMALLINT NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    CONSTRAINT ck_dim_monthly_balance_month_start
        CHECK (EXTRACT(DAY FROM month_start) = 1),
    CONSTRAINT ck_dim_monthly_balance_key
        CHECK (month_key = year * 100 + month),
    CONSTRAINT ck_dim_monthly_balance_quarter
        CHECK (quarter = (month - 1) / 3 + 1)
);

CREATE TABLE analytics.dim_monthly_balance_metric (
    metric_key BIGINT PRIMARY KEY,
    balance_side TEXT NOT NULL CHECK (balance_side IN ('DEMANDA', 'OFERTA')),
    metric_name TEXT NOT NULL CHECK (BTRIM(metric_name) <> ''),
    unit_code TEXT NOT NULL CHECK (unit_code = 'GWh'),
    CONSTRAINT uq_dim_monthly_balance_metric UNIQUE (balance_side, metric_name)
);

CREATE TABLE analytics.fact_monthly_balance (
    month_key INTEGER NOT NULL
        REFERENCES analytics.dim_monthly_balance_month(month_key),
    metric_key BIGINT NOT NULL
        REFERENCES analytics.dim_monthly_balance_metric(metric_key),
    value_gwh NUMERIC NOT NULL
        CHECK (value_gwh < 'Infinity'::NUMERIC AND value_gwh > '-Infinity'::NUMERIC),
    core_balance_value_id BIGINT NOT NULL UNIQUE
        REFERENCES core.monthly_balance_values(balance_value_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (month_key, metric_key)
);

CREATE INDEX idx_fact_monthly_balance_metric
    ON analytics.fact_monthly_balance(metric_key);

COMMENT ON TABLE analytics.dim_monthly_balance_month IS
    'Month dimension for CAMMESA Balance Mensual, separate from daily analytics.dim_date.';
COMMENT ON TABLE analytics.dim_monthly_balance_metric IS
    'Energy balance component dimension, aligned with Core metric IDs.';
COMMENT ON TABLE analytics.fact_monthly_balance IS
    'One component observation per month and metric in GWh; no formula totals.';
