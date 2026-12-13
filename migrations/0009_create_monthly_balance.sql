-- CAMMESA Balance Mensual: source cells in Staging and component observations in Core.

CREATE TABLE staging.monthly_balance_values (
    staging_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id BIGINT NOT NULL REFERENCES metadata.ingestion_runs(run_id),
    source_row_number INTEGER NOT NULL CHECK (source_row_number > 0),
    source_column_number INTEGER NOT NULL CHECK (source_column_number > 2),
    balance_side TEXT NOT NULL CHECK (balance_side IN ('DEMANDA', 'OFERTA')),
    metric_name TEXT NOT NULL CHECK (BTRIM(metric_name) <> ''),
    period_month DATE NOT NULL CHECK (EXTRACT(DAY FROM period_month) = 1),
    unit_code TEXT NOT NULL CHECK (unit_code = 'GWh'),
    value_gwh NUMERIC NOT NULL CHECK (value_gwh < 'Infinity'::NUMERIC AND value_gwh > '-Infinity'::NUMERIC),
    is_total BOOLEAN NOT NULL,
    source_formula TEXT,
    loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_staging_monthly_balance_cell UNIQUE (run_id, source_row_number, source_column_number),
    CONSTRAINT uq_staging_monthly_balance_metric UNIQUE (run_id, balance_side, metric_name, period_month),
    CONSTRAINT ck_staging_monthly_balance_formula CHECK (
        (is_total AND source_formula IS NOT NULL)
        OR (NOT is_total AND source_formula IS NULL)
    )
);

CREATE INDEX idx_staging_monthly_balance_run ON staging.monthly_balance_values(run_id);

CREATE TABLE core.monthly_balance_metrics (
    metric_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    balance_side TEXT NOT NULL CHECK (balance_side IN ('DEMANDA', 'OFERTA')),
    metric_name TEXT NOT NULL CHECK (BTRIM(metric_name) <> ''),
    unit_code TEXT NOT NULL CHECK (unit_code = 'GWh'),
    CONSTRAINT uq_core_monthly_balance_metric UNIQUE (balance_side, metric_name)
);

CREATE TABLE core.monthly_balance_values (
    balance_value_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    metric_id BIGINT NOT NULL REFERENCES core.monthly_balance_metrics(metric_id),
    period_month DATE NOT NULL CHECK (EXTRACT(DAY FROM period_month) = 1),
    value_gwh NUMERIC NOT NULL CHECK (value_gwh < 'Infinity'::NUMERIC AND value_gwh > '-Infinity'::NUMERIC),
    staging_id BIGINT NOT NULL UNIQUE REFERENCES staging.monthly_balance_values(staging_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_core_monthly_balance_observation UNIQUE (metric_id, period_month)
);

CREATE INDEX idx_core_monthly_balance_period ON core.monthly_balance_values(period_month);

COMMENT ON TABLE staging.monthly_balance_values IS
    'CAMMESA monthly balance source cells, including formula totals for reconciliation.';
COMMENT ON COLUMN staging.monthly_balance_values.value_gwh IS
    'Cached value of the original source cell, in gigawatt-hours.';
COMMENT ON TABLE core.monthly_balance_values IS
    'Monthly balance component observations; formula totals are excluded to prevent double counting.';
