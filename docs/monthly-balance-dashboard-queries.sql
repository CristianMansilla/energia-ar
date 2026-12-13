-- EnergiaAR · Nueva pestaña "Balance energético" (CAMMESA Balance Mensual)
-- Seis consultas independientes sobre analytics.fact_monthly_balance.
-- En Metabase configurar {{anio}} y {{mes}} como Field Filters opcionales
-- sobre analytics.dim_monthly_balance_month.year y .month; {{lado}} sobre
-- analytics.dim_monthly_balance_metric.balance_side y {{concepto}} sobre
-- analytics.dim_monthly_balance_metric.metric_name. Las dimensiones van sin
-- alias para que Metabase pueda expandir el nombre completo de cada campo.
-- No agregar filtros de provincia: el archivo carece de esa granularidad.
-- Usar sólo el bloque SQL de cada pregunta al crear una tarjeta.

-- QUERY 1: Demanda total del período seleccionado.
-- Pregunta: ¿Cuántos GWh suma el lado DEMANDA del balance?
-- Gráfico: número KPI. Ejes: no aplica; unidad GWh, 1 decimal.
-- Filtros: año y mes. Orden: no aplica.
-- Interpretación: suma de seis componentes DEMANDA; nunca sumar OFERTA aquí.
-- Límite: incluye Exportacion, Bombeo, Consumos Internos y Perdidas según la fuente;
-- no equivale automáticamente a consumo final ni a las 22 series provinciales.
SELECT ROUND(SUM(f.value_gwh), 1) AS demanda_balance_gwh
FROM analytics.fact_monthly_balance AS f
JOIN analytics.dim_monthly_balance_month
  ON analytics.dim_monthly_balance_month.month_key = f.month_key
JOIN analytics.dim_monthly_balance_metric
  ON analytics.dim_monthly_balance_metric.metric_key = f.metric_key
WHERE {{anio}} AND {{mes}}
  AND analytics.dim_monthly_balance_metric.balance_side = 'DEMANDA';


-- QUERY 2: Evolución mensual de los dos lados del balance.
-- Pregunta: ¿Cómo evolucionan DEMANDA y OFERTA mes a mes?
-- Gráfico: línea con dos series; X mes, Y GWh, serie lado; 1 decimal.
-- Filtros: año, mes y lado. Orden: mes ascendente, lado.
-- Interpretación: cada lado se suma por separado; su coincidencia es una
-- identidad del balance. Límite: no sumar ambas series como energía total.
SELECT analytics.dim_monthly_balance_month.month_start AS mes,
       analytics.dim_monthly_balance_metric.balance_side AS lado,
       ROUND(SUM(f.value_gwh), 1) AS gwh
FROM analytics.fact_monthly_balance AS f
JOIN analytics.dim_monthly_balance_month
  ON analytics.dim_monthly_balance_month.month_key = f.month_key
JOIN analytics.dim_monthly_balance_metric
  ON analytics.dim_monthly_balance_metric.metric_key = f.metric_key
WHERE {{anio}} AND {{mes}} AND {{lado}}
GROUP BY analytics.dim_monthly_balance_month.month_start,
         analytics.dim_monthly_balance_metric.balance_side
ORDER BY mes, lado;


-- QUERY 3: Composición mensual de la oferta.
-- Pregunta: ¿Cuánto aporta cada componente de OFERTA por mes?
-- Gráfico: áreas o barras apiladas; X mes, Y GWh, serie concepto; 1 decimal.
-- Filtros: año, mes y concepto. Orden: mes y concepto.
-- Interpretación: Térmica, Nuclear, Renovable, Hidráulica e Importacion.
-- Límite: el total rotulado "TOTAL GENERACION" en el Excel incluye Importacion;
-- no interpretar la suma como generación doméstica pura.
SELECT analytics.dim_monthly_balance_month.month_start AS mes,
       analytics.dim_monthly_balance_metric.metric_name AS concepto,
       ROUND(SUM(f.value_gwh), 1) AS oferta_gwh
FROM analytics.fact_monthly_balance AS f
JOIN analytics.dim_monthly_balance_month
  ON analytics.dim_monthly_balance_month.month_key = f.month_key
JOIN analytics.dim_monthly_balance_metric
  ON analytics.dim_monthly_balance_metric.metric_key = f.metric_key
WHERE {{anio}} AND {{mes}} AND {{concepto}}
  AND analytics.dim_monthly_balance_metric.balance_side = 'OFERTA'
GROUP BY analytics.dim_monthly_balance_month.month_start,
         analytics.dim_monthly_balance_metric.metric_name
ORDER BY mes, concepto;


-- QUERY 4: Composición mensual de la demanda del balance.
-- Pregunta: ¿Cómo se distribuye DEMANDA entre sus conceptos?
-- Gráfico: barras apiladas; X mes, Y GWh, serie concepto; 1 decimal.
-- Filtros: año, mes y concepto. Orden: mes y concepto.
-- Interpretación: cada concepto aparece una vez, sin la fila de fórmula total.
-- Límite: Exportacion es un componente del lado DEMANDA de esta fuente.
SELECT analytics.dim_monthly_balance_month.month_start AS mes,
       analytics.dim_monthly_balance_metric.metric_name AS concepto,
       ROUND(SUM(f.value_gwh), 1) AS demanda_gwh
FROM analytics.fact_monthly_balance AS f
JOIN analytics.dim_monthly_balance_month
  ON analytics.dim_monthly_balance_month.month_key = f.month_key
JOIN analytics.dim_monthly_balance_metric
  ON analytics.dim_monthly_balance_metric.metric_key = f.metric_key
WHERE {{anio}} AND {{mes}} AND {{concepto}}
  AND analytics.dim_monthly_balance_metric.balance_side = 'DEMANDA'
GROUP BY analytics.dim_monthly_balance_month.month_start,
         analytics.dim_monthly_balance_metric.metric_name
ORDER BY mes, concepto;


-- QUERY 5: Participación de la categoría renovable publicada por CAMMESA.
-- Pregunta: ¿Qué porcentaje de OFERTA representa "Renovable (Ley 27 191)"?
-- Gráfico: línea; X mes, Y porcentaje; formato 1 decimal y símbolo %.
-- Filtros: año y mes. Orden: mes ascendente.
-- Interpretación: numerador dividido por los cinco componentes OFERTA.
-- Límite: esta etiqueta no demuestra que incluya toda energía renovable;
-- Hidráulica figura como componente independiente.
SELECT analytics.dim_monthly_balance_month.month_start AS mes,
       ROUND(
         100 * SUM(f.value_gwh) FILTER (
           WHERE analytics.dim_monthly_balance_metric.metric_name = 'Renovable (Ley 27 191)'
         ) / NULLIF(SUM(f.value_gwh), 0), 1
       ) AS renovable_porcentaje
FROM analytics.fact_monthly_balance AS f
JOIN analytics.dim_monthly_balance_month
  ON analytics.dim_monthly_balance_month.month_key = f.month_key
JOIN analytics.dim_monthly_balance_metric
  ON analytics.dim_monthly_balance_metric.metric_key = f.metric_key
WHERE {{anio}} AND {{mes}}
  AND analytics.dim_monthly_balance_metric.balance_side = 'OFERTA'
GROUP BY analytics.dim_monthly_balance_month.month_start
ORDER BY mes;


-- QUERY 6: Importacion y Exportacion informadas en el balance.
-- Pregunta: ¿Cómo varían ambos componentes de intercambio por mes?
-- Gráfico: barras agrupadas; X mes, Y GWh, series importación/exportación.
-- Filtros: año y mes. Orden: mes ascendente; 1 decimal.
-- Interpretación: Importacion pertenece a OFERTA y Exportacion a DEMANDA.
-- Límite: no inferir saldo comercial o flujos físicos fuera de estas categorías.
SELECT analytics.dim_monthly_balance_month.month_start AS mes,
       ROUND(SUM(f.value_gwh) FILTER (
         WHERE analytics.dim_monthly_balance_metric.balance_side = 'OFERTA'
           AND analytics.dim_monthly_balance_metric.metric_name = 'Importacion'
       ), 1) AS importacion_gwh,
       ROUND(SUM(f.value_gwh) FILTER (
         WHERE analytics.dim_monthly_balance_metric.balance_side = 'DEMANDA'
           AND analytics.dim_monthly_balance_metric.metric_name = 'Exportacion'
       ), 1) AS exportacion_gwh
FROM analytics.fact_monthly_balance AS f
JOIN analytics.dim_monthly_balance_month
  ON analytics.dim_monthly_balance_month.month_key = f.month_key
JOIN analytics.dim_monthly_balance_metric
  ON analytics.dim_monthly_balance_metric.metric_key = f.metric_key
WHERE {{anio}} AND {{mes}}
GROUP BY analytics.dim_monthly_balance_month.month_start
ORDER BY mes;
