-- Read-only reconciliation for CAMMESA Balance Mensual after both monthly commands.
-- Run with psql against the intended database. Every mismatch count should be 0.

SELECT
    (SELECT count(*) FROM core.monthly_balance_values) AS core_rows,
    (SELECT count(*) FROM analytics.fact_monthly_balance) AS fact_rows,
    (SELECT count(*) FROM analytics.dim_monthly_balance_month) AS months,
    (SELECT count(*) FROM analytics.dim_monthly_balance_metric) AS metrics;

WITH selected AS (
    SELECT DISTINCT ON (v.balance_side, v.metric_name, v.period_month)
        v.staging_id, v.balance_side, v.metric_name, v.period_month,
        v.unit_code, v.value_gwh
    FROM staging.monthly_balance_values v
    JOIN metadata.ingestion_runs r USING (run_id)
    WHERE NOT v.is_total AND r.pipeline_name = 'cammesa_monthly_balance'
      AND r.status = 'SUCCESS'
    ORDER BY v.balance_side, v.metric_name, v.period_month,
             r.finished_at DESC, r.run_id DESC, v.staging_id DESC
)
SELECT count(*) AS selected_source_components,
       count(*) FILTER (WHERE c.balance_value_id IS NULL) AS missing_core_rows,
       count(*) FILTER (
         WHERE c.balance_value_id IS NOT NULL
           AND (c.staging_id IS DISTINCT FROM s.staging_id
                OR c.value_gwh IS DISTINCT FROM s.value_gwh)
       ) AS wrong_core_rows
FROM selected s
LEFT JOIN core.monthly_balance_metrics m
  ON m.balance_side = s.balance_side AND m.metric_name = s.metric_name
 AND m.unit_code = s.unit_code
LEFT JOIN core.monthly_balance_values c
  ON c.metric_id = m.metric_id AND c.period_month = s.period_month;

SELECT
    count(*) FILTER (
        WHERE s.staging_id IS NULL OR s.is_total
           OR s.period_month IS DISTINCT FROM c.period_month
           OR s.value_gwh IS DISTINCT FROM c.value_gwh
           OR s.balance_side IS DISTINCT FROM m.balance_side
           OR s.metric_name IS DISTINCT FROM m.metric_name
           OR s.unit_code IS DISTINCT FROM m.unit_code
    ) AS staging_core_mismatches,
    count(*) FILTER (
        WHERE f.core_balance_value_id IS NULL
           OR f.value_gwh IS DISTINCT FROM c.value_gwh
           OR f.metric_key IS DISTINCT FROM c.metric_id
           OR dm.month_start IS DISTINCT FROM c.period_month
           OR am.balance_side IS DISTINCT FROM m.balance_side
           OR am.metric_name IS DISTINCT FROM m.metric_name
           OR am.unit_code IS DISTINCT FROM m.unit_code
    ) AS core_analytics_mismatches
FROM core.monthly_balance_values c
JOIN core.monthly_balance_metrics m USING (metric_id)
LEFT JOIN staging.monthly_balance_values s ON s.staging_id = c.staging_id
LEFT JOIN analytics.fact_monthly_balance f
  ON f.core_balance_value_id = c.balance_value_id
LEFT JOIN analytics.dim_monthly_balance_month dm ON dm.month_key = f.month_key
LEFT JOIN analytics.dim_monthly_balance_metric am ON am.metric_key = f.metric_key;

WITH latest_totals AS (
    SELECT DISTINCT ON (v.balance_side, v.period_month)
        v.balance_side, v.period_month, v.value_gwh
    FROM staging.monthly_balance_values v
    JOIN metadata.ingestion_runs r USING (run_id)
    WHERE v.is_total AND r.pipeline_name = 'cammesa_monthly_balance'
      AND r.status = 'SUCCESS'
    ORDER BY v.balance_side, v.period_month,
             r.finished_at DESC, r.run_id DESC, v.staging_id DESC
), core_sides AS (
    SELECT m.balance_side, c.period_month, sum(c.value_gwh) AS value_gwh
    FROM core.monthly_balance_values c
    JOIN core.monthly_balance_metrics m USING (metric_id)
    GROUP BY m.balance_side, c.period_month
), fact_sides AS (
    SELECT m.balance_side, d.month_start AS period_month,
           sum(f.value_gwh) AS value_gwh
    FROM analytics.fact_monthly_balance f
    JOIN analytics.dim_monthly_balance_metric m USING (metric_key)
    JOIN analytics.dim_monthly_balance_month d USING (month_key)
    GROUP BY m.balance_side, d.month_start
)
SELECT count(*) AS side_months,
       max(abs(c.value_gwh - t.value_gwh)) AS max_stage_total_delta_gwh,
       max(abs(c.value_gwh - f.value_gwh)) AS max_core_fact_delta_gwh,
       count(*) FILTER (WHERE t.value_gwh IS NULL OR f.value_gwh IS NULL)
           AS missing_side_months
FROM core_sides c
LEFT JOIN latest_totals t USING (balance_side, period_month)
LEFT JOIN fact_sides f USING (balance_side, period_month);

SELECT count(*) AS duplicate_fact_keys FROM (
    SELECT month_key, metric_key
    FROM analytics.fact_monthly_balance
    GROUP BY month_key, metric_key HAVING count(*) > 1
) d;
