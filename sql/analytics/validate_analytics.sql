-- Script: validate_analytics
-- Description: Reconcile row counts and total demand_mwh between core and analytics.
--
-- Raises an exception if core.hourly_demand and analytics.fact_hourly_demand
-- do not match in row count or total demand_mwh.

DO $$
DECLARE
    v_core_count BIGINT;
    v_analytics_count BIGINT;
    v_core_sum NUMERIC;
    v_analytics_sum NUMERIC;
BEGIN
    SELECT
        COUNT(*),
        COALESCE(SUM(demand_mwh), 0)
    INTO
        v_core_count,
        v_core_sum
    FROM core.hourly_demand;

    SELECT
        COUNT(*),
        COALESCE(SUM(demand_mwh), 0)
    INTO
        v_analytics_count,
        v_analytics_sum
    FROM analytics.fact_hourly_demand;

    IF v_core_count <> v_analytics_count THEN
        RAISE EXCEPTION
            'Row count mismatch between core.hourly_demand (%) and analytics.fact_hourly_demand (%)',
            v_core_count,
            v_analytics_count;
    END IF;

    IF v_core_sum <> v_analytics_sum THEN
        RAISE EXCEPTION
            'Total demand_mwh mismatch between core.hourly_demand (%) and analytics.fact_hourly_demand (%)',
            v_core_sum,
            v_analytics_sum;
    END IF;

    RAISE NOTICE
        'Analytics reconciliation passed: rows=%, total_demand_mwh=%',
        v_analytics_count,
        v_analytics_sum;
END $$;
