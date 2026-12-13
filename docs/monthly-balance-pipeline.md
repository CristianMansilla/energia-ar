# Balance Mensual de CAMMESA — de Bronze a Analytics

Esta ampliación opcional procesa el archivo CAM-003 y deja intacto el comando de demanda horaria. El [perfilado reproducible](data-profiling/monthly-balance.md) fija el contrato observado. Hay dos comandos independientes: `Bronze → Metadata → Staging → Core` y `Core → Analytics`. Las [seis consultas nuevas](monthly-balance-dashboard-queries.sql) están listas para configurar una pestaña en Metabase; no se ha creado esa pestaña ni se ha desplegado en AWS.

## Decisiones del modelo

La fuente es el mismo proveedor `CAMMESA` de `metadata.data_sources`. El nombre del pipeline, `cammesa_monthly_balance`, distingue sus ejecuciones de `cammesa_hourly_demand`. `metadata.source_files` identifica proveedor, nombre y SHA-256; `metadata.ingestion_runs` conserva estado, contadores y errores. No se agregaron tablas de Metadata ni dependencias Python.

Las migraciones nuevas son [0009_create_monthly_balance.sql](../migrations/0009_create_monthly_balance.sql) y [0010_create_monthly_balance_analytics.sql](../migrations/0010_create_monthly_balance_analytics.sql). Se eligieron tras comprobar que `main` y las ramas remotas visibles llegaban hasta 0008; la numeración debe volver a verificarse antes de integrar otros desarrollos paralelos. No se modificó la migración 0008 ni las tablas horarias de Agustina.

| Tabla | Granularidad y claves | Uso |
| --- | --- | --- |
| `staging.monthly_balance_values` | Una celda del Excel por `run_id`, fila y columna; única también por ejecución, lado, concepto y mes | Conserva los 506 componentes y 92 totales, la fórmula de cada total, coordenadas, valor y unidad GWh definida por el contrato del archivo. |
| `core.monthly_balance_metrics` | Una fila por lado (`DEMANDA`/`OFERTA`) y nombre original del concepto; `metric_id` como PK | Catálogo normalizado de 11 componentes, con `unit_code='GWh'`. |
| `core.monthly_balance_values` | Una observación por `metric_id` y primer día de mes | Sólo componentes; `staging_id` único permite seguir la versión de origen. |
| `analytics.dim_monthly_balance_month` | Un mes por clave `YYYYMM` y `month_start` único | Año, mes y trimestre; dimensión independiente de `analytics.dim_date`, que tiene granularidad diaria. |
| `analytics.dim_monthly_balance_metric` | Una métrica por `metric_key`, alineada con `core.monthly_balance_metrics.metric_id` | Lado, nombre y unidad GWh para filtrar hechos. |
| `analytics.fact_monthly_balance` | Una observación por mes × métrica, con ambas FK dimensionales | `value_gwh NUMERIC` y vínculo único a la observación Core. No incluye totales de fórmula. |

```mermaid
erDiagram
    SOURCE_FILES ||--o{ INGESTION_RUNS : file_id
    INGESTION_RUNS ||--o{ STAGING_MONTHLY_BALANCE_VALUES : run_id
    MONTHLY_BALANCE_METRICS ||--o{ CORE_MONTHLY_BALANCE_VALUES : metric_id
    STAGING_MONTHLY_BALANCE_VALUES ||--o| CORE_MONTHLY_BALANCE_VALUES : staging_id
    DIM_MONTHLY_BALANCE_MONTH ||--o{ FACT_MONTHLY_BALANCE : month_key
    DIM_MONTHLY_BALANCE_METRIC ||--o{ FACT_MONTHLY_BALANCE : metric_key
    CORE_MONTHLY_BALANCE_VALUES ||--o| FACT_MONTHLY_BALANCE : core_balance_value_id
```

El valor puede ser negativo si CAMMESA lo publica como ajuste o intercambio; la ausencia de un valor se rechaza y nunca se convierte en cero. El período se guarda como `DATE` con día 1, sin inventar fechas diarias. No se añadieron provincias ni claves geográficas: este archivo es un balance agregado sin entidades territoriales. En Core la observación tiene FK a métrica y fecha escalar, sin una entidad de período separada. En Analytics, la tabla de hechos sí materializa una relación N:N entre mes y métrica mediante dos FK y una clave primaria compuesta. Es una asociación natural de los datos, pero pertenece al modelo dimensional y no se presenta como una segunda relación N:N física del modelo transaccional.

## Extracción, auditoría e idempotencia

El extractor exige la hoja, unidad, encabezados, 13 rótulos, meses únicos y consecutivos y fórmulas de total observados. El orden de columnas mensuales puede variar porque cada columna conserva su fecha; meses duplicados o faltantes se rechazan. Un reordenamiento de filas o cambio de rótulos se detiene para revisar el contrato, en vez de asignar cifras al concepto incorrecto. Lee los valores calculados de las fórmulas y los contrasta con sus componentes y con el balance entre secciones. Una discrepancia mayor que `0,000001 GWh`, un nulo, una estructura nueva o una caché de fórmula ausente detiene la carga. Los errores indican coordenada o mes. El script de profiling informa el hash y las dimensiones del archivo sin modificarlo.

La ingesta utiliza el File Registry y Run Manager existentes, bloqueo asesor por `file_id` y `COPY` dentro de la transacción de carga. Confirma `RUNNING` antes del procesamiento; confirma carga y `SUCCESS` juntos. Ante un error, revierte todas las celdas de esa ejecución y registra `FAILED` en otra transacción. Comprueba nuevamente el hash antes de completar para detectar una modificación del original durante la lectura. Una versión ya exitosa produce `SKIPPED`, sin nueva carga.

Core selecciona componentes de ejecuciones `SUCCESS` del pipeline mensual, ordenados por `finished_at`, `run_id` y `staging_id`. Una versión posterior reemplaza las observaciones que contiene; las demás permanecen. `INSERT ... ON CONFLICT` actualiza valor y `staging_id` cuando alguno cambia. Por eso una nueva versión puede actualizar el **linaje** de una observación aunque su cifra se repita. Reejecutar el mismo archivo sin cambios no reescribe Core. El bloqueo de Core serializa la selección y el upsert.

La [carga mensual de Analytics](../src/energia_ar/analytics/monthly_balance.py) inserta meses, conceptos y hechos desde Core dentro de una transacción y bloquea sólo sus tres tablas nuevas. `ON CONFLICT` evita duplicados y actualiza hechos únicamente cuando cambian importe o vínculo Core. Comprueba conteos, importes por mes y métrica y linaje antes del commit; un error revierte toda la carga. No borra dimensiones compartidas ni toca `analytics.dim_date`, `dim_hour`, `dim_province` o `fact_hourly_demand`.

## Ejecución y validación

Con PostgreSQL configurado en un `.env` propio del worktree, aplicar las migraciones 0001–0010 en orden **sólo en una base nueva**. No reutilizar la base principal para validar este desarrollo. Las migraciones no se aplican con los comandos del pipeline. Como los archivos de Bronze están excluidos de Git, un worktree nuevo no los copia: pasar la ruta del Excel original del directorio principal o colocarlo en `data/bronze/cammesa/excel/Balance Mensual.xlsx` dentro del worktree:

```powershell
uv run --locked python scripts/profile_monthly_balance.py --file "<ruta>/Balance Mensual.xlsx"
uv run --locked python scripts/run_monthly_balance_pipeline.py --file "<ruta>/Balance Mensual.xlsx"
uv run --locked python scripts/run_monthly_balance_analytics.py
```

El comando original `uv run --locked python scripts/run_pipeline.py` sigue procesando únicamente Georef y demanda horaria hasta Core. La [carga horaria de Analytics](../sql/analytics/load_star_schema.sql) y su [conciliación](../sql/analytics/validate_analytics.sql) son SQL independientes. Los comandos mensuales también son independientes y manuales; devuelven 0 al completar o 1 ante un error. La [propuesta de orquestación configurable](pipeline-orchestration-proposal.md) plantea perfiles, selección genérica de datasets y capas, registro de implementaciones y resolución de dependencias. Es un diseño para una rama posterior; ninguno de sus argumentos nuevos está implementado aquí.

Para verificar una ejecución con el archivo perfilado:

```sql
SELECT status, rows_read, rows_loaded, rows_rejected
FROM metadata.ingestion_runs
WHERE pipeline_name = 'cammesa_monthly_balance'
ORDER BY run_id DESC LIMIT 5;

SELECT count(*), count(*) FILTER (WHERE is_total), count(DISTINCT period_month)
FROM staging.monthly_balance_values;

SELECT count(*), count(DISTINCT metric_id), count(DISTINCT period_month)
FROM core.monthly_balance_values;

SELECT count(*), count(DISTINCT month_key), count(DISTINCT metric_key)
FROM analytics.fact_monthly_balance;
```

La validación real en PostgreSQL desechable aplicó 0001–0010 y ejecutó también el pipeline horario original: 24 jurisdicciones, 22 equivalencias y 739.200 observaciones Core en **30,72 s**. El Balance Mensual cargó **598** filas Staging (92 totales), **11** métricas y **506** observaciones Core en **4,97 s**; Analytics quedó con **46** meses, 11 métricas y 506 hechos. El segundo recorrido mensual registró `SKIPPED`, 0 nuevas filas Staging, 0 escrituras Core y 0 escrituras Analytics; Core tardó **0,08 s**. Los tiempos son observaciones locales, no garantías.

El [SQL de validación](../sql/monthly_balance/validate.sql) obtuvo 0 diferencias por registro entre Staging, Core y Analytics, 0 hechos duplicados y 0 meses/lados faltantes. Los 92 totales del Excel difirieron de las sumas Core como máximo `0,00000000000301 GWh`; Core y Analytics coincidieron exactamente por lado y mes. Las 92 filas de totales se conservan en Staging para conciliación y se excluyen de hechos para evitar dobles conteos.

Las pruebas de integración nuevas exigen `MONTHLY_BALANCE_TEST_DATABASE` con el nombre de una base desechable terminada en `_test`, además de `POSTGRES_DB` igual a ese nombre. Sin esa condición se omiten; nunca deben ejecutarse contra la base principal. Cubren éxito, dimensiones, hechos, linaje, negativos válidos, repetición, corrección de una versión y rollback. Las unitarias cubren lectura, coordenadas, fórmulas, nulos, meses nuevos o reordenados y meses duplicados/faltantes. CI aplicaría 0009–0010 con su bucle de migraciones, pero sus pruebas de integración mensual se omiten por seguridad mientras no exista allí una base dedicada. Para habilitarlas, la propuesta es crear una base `*_test` separada en el job, aplicarle las migraciones y definir `MONTHLY_BALANCE_TEST_DATABASE` sólo para esas pruebas; esto requiere coordinar la edición del workflow compartido.

## Consultas y propuesta de pestaña Metabase

Las [seis consultas independientes](monthly-balance-dashboard-queries.sql) se ejecutaron con filtros neutros sobre datos reales y devolvieron 1, 92, 230, 276, 46 y 46 filas. Metabase aún no contiene estas tarjetas. La propuesta es una pestaña **Balance energético** separada de las cuatro pestañas horarias, con filtros de año y mes y, donde corresponde, lado y concepto; no usar filtro provincial.

Distribución sugerida: arriba el KPI de demanda del balance; debajo la evolución mensual de demanda y oferta como dos series; luego dos gráficos de composición separados, uno por lado; al final la participación de `Renovable (Ley 27 191)` dentro de Oferta y la comparación de Importacion/Exportacion. Cada tarjeta debe usar sólo componentes, sin incluir fórmulas de totales como filas adicionales. El título debe indicar GWh o porcentaje y aclarar que 2026 termina en octubre.

Una comparación con demanda horaria exigiría convertir MWh a GWh, agregar a mes y comprobar cobertura territorial y semántica de ambos indicadores. Las 22 series provinciales no prueban por sí mismas igualdad con `TOTAL DEMANDA` del balance agregado. No se reparten valores mensuales artificialmente entre provincias, días u horas.
