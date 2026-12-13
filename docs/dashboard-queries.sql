-- =============================================================================
-- EnergiaAR · Consultas del dashboard "Demanda eléctrica por provincia"
-- =============================================================================
--
-- 9 consultas SQL para Metabase, contra el modelo estrella del schema
-- analytics (migración 0008): fact_hourly_demand, dim_date, dim_hour y
-- dim_province. 4 pestañas: KPIs, Tendencias, Ranking y Segmentación.
--
-- Cómo cargar cada consulta en Metabase
-- -------------------------------------
-- 1. Nueva → Consulta SQL → base de datos EnergiaAR.
-- 2. Pegar la consulta (solo el bloque SQL, sin los comentarios de arriba).
-- 3. En el panel de variables, configurar las 3 variables como "Field Filter":
--      anio       → Dim Date     → Year           (widget: Número / Igual a)
--      mes        → Dim Date     → Month          (widget: Número / Igual a)
--      provincia  → Dim Province → Province Name  (widget: Texto / Es)
--    Las 3 opcionales (sin "Requerido"). Si quedan vacías, Metabase las
--    reemplaza por 1 = 1 y la consulta usa todos los datos.
-- 4. Elegir la visualización indicada en cada consulta y guardar la pregunta
--    en la colección del dashboard.
-- 5. En el dashboard, crear los filtros Año, Mes y Provincia y conectarlos a la
--    variable del mismo nombre en cada tarjeta.
--
-- Reglas comunes
-- --------------
-- - La demanda siempre es SUM(demand_mwh). Totales en GWh (/ 1000) y detalle
--   horario en MWh.
-- - analytics.dim_date y analytics.dim_province van SIN alias: el Field Filter
--   genera el nombre completo de la tabla ("analytics"."dim_date"."year") y
--   falla si la tabla tiene alias.
-- - El pico y el perfil horario usan la suma de todas las provincias por fecha
--   y hora. Con el filtro Provincia muestran solo esa provincia.
-- - El día de la semana sale de la fecha (ISODOW: 1 = lunes … 7 = domingo).
-- - 2026 tiene datos hasta octubre: las comparaciones entre años lo aclaran.
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 1. KPIs · ¿Cuánta energía se demandó en el período?
-- Visualización: Número. Título: "Demanda total (GWh)".
-- -----------------------------------------------------------------------------
SELECT
    ROUND(SUM(f.demand_mwh) / 1000, 1) AS total_gwh
FROM analytics.fact_hourly_demand AS f
JOIN analytics.dim_date
    ON analytics.dim_date.date_key = f.date_key
JOIN analytics.dim_province
    ON analytics.dim_province.province_key = f.province_key
WHERE {{anio}} AND {{mes}} AND {{provincia}};


-- -----------------------------------------------------------------------------
-- 2. KPIs · ¿Cuál fue la hora de mayor demanda del país y cuándo?
-- Suma todas las provincias por fecha y hora y toma la mayor.
-- Visualización: Detalle (o Tabla de una fila). Título: "Hora pico (MWh)".
-- -----------------------------------------------------------------------------
SELECT
    analytics.dim_date.full_date AS fecha,
    h.hour_label AS hora,
    ROUND(SUM(f.demand_mwh), 1) AS demanda_mwh
FROM analytics.fact_hourly_demand AS f
JOIN analytics.dim_date
    ON analytics.dim_date.date_key = f.date_key
JOIN analytics.dim_hour AS h
    ON h.hour_key = f.hour_key
JOIN analytics.dim_province
    ON analytics.dim_province.province_key = f.province_key
WHERE {{anio}} AND {{mes}} AND {{provincia}}
GROUP BY analytics.dim_date.full_date, h.hour_key, h.hour_label
ORDER BY SUM(f.demand_mwh) DESC, analytics.dim_date.full_date, h.hour_key
LIMIT 1;


-- -----------------------------------------------------------------------------
-- 3. KPIs · ¿Cuánta energía se demanda en un día promedio?
-- Total del período dividido por la cantidad de días con datos.
-- Visualización: Número. Título: "Demanda promedio diaria (MWh)".
-- -----------------------------------------------------------------------------
SELECT
    ROUND(SUM(f.demand_mwh) / COUNT(DISTINCT f.date_key), 1) AS mwh_por_dia
FROM analytics.fact_hourly_demand AS f
JOIN analytics.dim_date
    ON analytics.dim_date.date_key = f.date_key
JOIN analytics.dim_province
    ON analytics.dim_province.province_key = f.province_key
WHERE {{anio}} AND {{mes}} AND {{provincia}};


-- -----------------------------------------------------------------------------
-- 4. Tendencias · ¿Cómo evolucionó la demanda mes a mes?
-- Visualización: Línea. Eje X: mes. Serie: anio. Valor: demanda_gwh.
-- Título: "Demanda mensual por año (GWh) · 2026 hasta octubre".
-- anio va como texto para que Metabase lo use como serie y no como valor.
-- -----------------------------------------------------------------------------
SELECT
    analytics.dim_date.year::TEXT AS anio,
    analytics.dim_date.month AS mes,
    MIN(analytics.dim_date.month_name) AS nombre_mes,
    ROUND(SUM(f.demand_mwh) / 1000, 1) AS demanda_gwh
FROM analytics.fact_hourly_demand AS f
JOIN analytics.dim_date
    ON analytics.dim_date.date_key = f.date_key
JOIN analytics.dim_province
    ON analytics.dim_province.province_key = f.province_key
WHERE {{anio}} AND {{mes}} AND {{provincia}}
GROUP BY analytics.dim_date.year, analytics.dim_date.month
ORDER BY analytics.dim_date.year, analytics.dim_date.month;


-- -----------------------------------------------------------------------------
-- 5. Tendencias · ¿Cómo cambia la demanda a lo largo del día?
-- Promedio, para cada hora, de la demanda total de las provincias.
-- Visualización: Línea. Eje X: hora (1 a 24). Valor: demanda_promedio_mwh.
-- Título: "Perfil horario promedio (MWh)".
-- -----------------------------------------------------------------------------
WITH demanda_por_hora AS (
    SELECT
        f.date_key,
        f.hour_key,
        SUM(f.demand_mwh) AS mwh
    FROM analytics.fact_hourly_demand AS f
    JOIN analytics.dim_date
        ON analytics.dim_date.date_key = f.date_key
    JOIN analytics.dim_province
        ON analytics.dim_province.province_key = f.province_key
    WHERE {{anio}} AND {{mes}} AND {{provincia}}
    GROUP BY f.date_key, f.hour_key
)
SELECT
    h.hour_key AS hora,
    h.hour_label AS etiqueta_hora,
    ROUND(AVG(d.mwh), 1) AS demanda_promedio_mwh
FROM demanda_por_hora AS d
JOIN analytics.dim_hour AS h
    ON h.hour_key = d.hour_key
GROUP BY h.hour_key, h.hour_label
ORDER BY h.hour_key;


-- -----------------------------------------------------------------------------
-- 6. Ranking · ¿Qué provincias demandan más?
-- Visualización: Barras horizontales (Fila). Eje: provincia. Valor: demanda_gwh.
-- Título: "Demanda por provincia (GWh)".
-- -----------------------------------------------------------------------------
SELECT
    analytics.dim_province.province_name AS provincia,
    ROUND(SUM(f.demand_mwh) / 1000, 1) AS demanda_gwh
FROM analytics.fact_hourly_demand AS f
JOIN analytics.dim_date
    ON analytics.dim_date.date_key = f.date_key
JOIN analytics.dim_province
    ON analytics.dim_province.province_key = f.province_key
WHERE {{anio}} AND {{mes}} AND {{provincia}}
GROUP BY analytics.dim_province.province_name
ORDER BY demanda_gwh DESC;


-- -----------------------------------------------------------------------------
-- 7. Ranking · ¿Qué parte del total aporta cada provincia?
-- Las 5 provincias con más demanda y el resto agrupado.
-- Visualización: Barras (Fila). Eje: provincia. Valor: porcentaje.
-- Título: "Participación en la demanda total (%)".
-- -----------------------------------------------------------------------------
WITH demanda_por_provincia AS (
    SELECT
        analytics.dim_province.province_name AS provincia,
        SUM(f.demand_mwh) AS mwh
    FROM analytics.fact_hourly_demand AS f
    JOIN analytics.dim_date
        ON analytics.dim_date.date_key = f.date_key
    JOIN analytics.dim_province
        ON analytics.dim_province.province_key = f.province_key
    WHERE {{anio}} AND {{mes}} AND {{provincia}}
    GROUP BY analytics.dim_province.province_name
),
ranking AS (
    SELECT
        provincia,
        mwh,
        ROW_NUMBER() OVER (ORDER BY mwh DESC, provincia) AS puesto
    FROM demanda_por_provincia
)
SELECT
    CASE WHEN puesto <= 5 THEN provincia ELSE 'Resto' END AS provincia,
    ROUND(100 * SUM(mwh) / SUM(SUM(mwh)) OVER (), 1) AS porcentaje
FROM ranking
GROUP BY CASE WHEN puesto <= 5 THEN provincia ELSE 'Resto' END
ORDER BY MIN(puesto);


-- -----------------------------------------------------------------------------
-- 8. Segmentación · ¿Se consume distinto en días hábiles y fines de semana?
-- Compara la demanda promedio por hora (no los totales: hay 5 días hábiles
-- y 2 de fin de semana), en cada franja del día.
-- Visualización: Barras agrupadas. Eje X: franja. Serie: tipo_dia.
-- Valor: demanda_promedio_mwh. Título: "Día hábil vs fin de semana (MWh por hora)".
-- -----------------------------------------------------------------------------
WITH demanda_por_hora AS (
    SELECT
        f.date_key,
        f.hour_key,
        analytics.dim_date.is_weekend,
        SUM(f.demand_mwh) AS mwh
    FROM analytics.fact_hourly_demand AS f
    JOIN analytics.dim_date
        ON analytics.dim_date.date_key = f.date_key
    JOIN analytics.dim_province
        ON analytics.dim_province.province_key = f.province_key
    WHERE {{anio}} AND {{mes}} AND {{provincia}}
    GROUP BY f.date_key, f.hour_key, analytics.dim_date.is_weekend
)
SELECT
    h.time_band AS franja,
    CASE WHEN d.is_weekend THEN 'Fin de semana' ELSE 'Día hábil' END AS tipo_dia,
    ROUND(AVG(d.mwh), 1) AS demanda_promedio_mwh
FROM demanda_por_hora AS d
JOIN analytics.dim_hour AS h
    ON h.hour_key = d.hour_key
GROUP BY h.time_band, d.is_weekend
ORDER BY MIN(h.hour_key), d.is_weekend;


-- -----------------------------------------------------------------------------
-- 9. Segmentación · ¿En qué día de la semana y hora se concentra la demanda?
-- Grilla de 24 horas × 7 días con la demanda promedio por hora (MWh).
-- Visualización: Tabla. La tabla dinámica de Metabase no funciona con SQL
-- nativo, por eso la consulta ya devuelve la grilla armada.
-- Escala de color: Configuración de la tabla → Formato condicional → columnas
-- lunes a domingo → "Rango de colores".
-- Título: "Demanda promedio por día y hora (MWh)".
-- -----------------------------------------------------------------------------
WITH demanda_por_hora AS (
    SELECT
        f.date_key,
        f.hour_key,
        EXTRACT(ISODOW FROM analytics.dim_date.full_date) AS dia_semana,
        SUM(f.demand_mwh) AS mwh
    FROM analytics.fact_hourly_demand AS f
    JOIN analytics.dim_date
        ON analytics.dim_date.date_key = f.date_key
    JOIN analytics.dim_province
        ON analytics.dim_province.province_key = f.province_key
    WHERE {{anio}} AND {{mes}} AND {{provincia}}
    GROUP BY f.date_key, f.hour_key, analytics.dim_date.full_date
)
SELECT
    h.hour_label AS hora,
    ROUND(AVG(d.mwh) FILTER (WHERE d.dia_semana = 1), 0) AS lunes,
    ROUND(AVG(d.mwh) FILTER (WHERE d.dia_semana = 2), 0) AS martes,
    ROUND(AVG(d.mwh) FILTER (WHERE d.dia_semana = 3), 0) AS miercoles,
    ROUND(AVG(d.mwh) FILTER (WHERE d.dia_semana = 4), 0) AS jueves,
    ROUND(AVG(d.mwh) FILTER (WHERE d.dia_semana = 5), 0) AS viernes,
    ROUND(AVG(d.mwh) FILTER (WHERE d.dia_semana = 6), 0) AS sabado,
    ROUND(AVG(d.mwh) FILTER (WHERE d.dia_semana = 7), 0) AS domingo
FROM demanda_por_hora AS d
JOIN analytics.dim_hour AS h
    ON h.hour_key = d.hour_key
GROUP BY h.hour_key, h.hour_label
ORDER BY h.hour_key;
