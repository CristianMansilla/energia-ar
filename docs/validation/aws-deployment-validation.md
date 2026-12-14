# Validación del despliegue AWS — 14/12/2026

Este registro resume las observaciones comunicadas durante el despliegue real. Distingue evidencia puntual de pruebas pendientes. El commit verificado en EC2 fue `494a0b7`, merge de PR #15; no se infiere que sea el HEAD remoto actual. La [validación local previa](infrastructure-smoke-test.md) corresponde a otro entorno y otras mediciones.

## Entorno e infraestructura verificados

| Componente | Observación |
| --- | --- |
| AWS | EC2 en `us-east-1`, Ubuntu 24.04.5 LTS, `x86_64`; repositorio `/home/ubuntu/energia-ar` |
| Recursos | Aproximadamente 7,6 GiB de memoria y 28 GiB utilizables en disco; tipo de instancia sin verificar |
| Herramientas | Git 2.43.0; Docker Engine 29.10.2; Compose v5.8.1; uv 0.13.15; Python 3.12.16; `uv sync --locked` |
| Contenedores | PostgreSQL 17.12 principal y de Metabase; Metabase v0.64.11.2; los tres `healthy` |
| Proxy | Caddy v2.11.9 como servicio del sistema, fuera de Compose |
| Salud Metabase | `http://127.0.0.1:4000/api/health` respondió `{"status":"ok"}` |
| HTTPS | `https://energia-ar.duckdns.org`; HTTP respondió `308 Permanent Redirect` con `Location: https://energia-ar.duckdns.org/` |

Metabase estaba ligado a `127.0.0.1:4000` y PostgreSQL a `127.0.0.1:5432`; Caddy exponía HTTPS. El Security Group admitía 22 sólo desde CIDR administrativo `/32` y 80/443 desde `0.0.0.0/0`. La conexión de Metabase a la base analítica usó el servicio Docker `postgres` y el rol `energia_ar_readonly`. `metabase-db` es la base separada de configuración. Los detalles y el diagrama están en [despliegue](../deployment.md#arquitectura-y-acceso).

En una medición puntual, Metabase registró `OOMKilled=false`, `RestartCount=0` y unos 1,267 GiB de memoria; PostgreSQL principal unos 177 MiB y la base interna unos 100 MiB. En una revisión posterior, tras aproximadamente cinco horas, los tres contenedores seguían `healthy`; había unos 5,4 GiB de memoria disponible, 7 GiB de disco usado y 22 GiB libres. Estas observaciones no son una prueba de carga, SLA ni garantía de capacidad.

## Fuentes y migraciones

Se transfirieron por SCP tres originales fuera de Git: `Demanda Horaria por Provincia.xlsx` (9.406.323 bytes), `Balance Mensual.xlsx` (55.977 bytes) y `provincias.json` (965 bytes), en las rutas de [despliegue](../deployment.md#entorno-y-fuentes). En la base nueva se aplicaron correctamente las migraciones 0001–0010. Se verificaron 17 tablas en `metadata`, `staging`, `core` y `analytics`. No se desplegaron Combustibles Diarios ni Precios Mensuales.

## Datos y conciliaciones

| Demanda horaria | Resultado en EC2 |
| --- | ---: |
| Jurisdicciones Georef | 24 |
| Equivalencias CAMMESA → Georef | 22 |
| Staging / Core / hechos Analytics | 739.200 / 739.200 / 739.200 |
| Dimensiones fecha / hora / provincia | 1.400 / 24 / 24 |
| Pipeline hasta Core | 23,41 s |
| Carga y conciliación Analytics | 10,904 s |
| Suma de demanda conciliada | 542214087.42600001686681823 MWh |

La conciliación horaria pasó. Las 24 jurisdicciones del catálogo y de la dimensión no significan que haya observaciones de demanda para las 24: el archivo contiene 22 series provinciales.

| Balance Mensual | Resultado en EC2 |
| --- | ---: |
| Staging / Core / hechos Analytics | 598 / 506 / 506 |
| Dimensiones mes / métrica | 46 / 11 |
| Pipeline hasta Core | 2,56 s |
| Comando Analytics | 0,175 s |

La conciliación mensual informó `missing_core_rows=0`, `wrong_core_rows=0`, `staging_core_mismatches=0`, `core_analytics_mismatches=0`, `missing_side_months=0` y `duplicate_fact_keys=0`. `max_stage_total_delta_gwh=0.00000000000301` y `max_core_fact_delta_gwh=0`. El primer valor es un residuo numérico extremadamente pequeño entre totales de Staging y agregados; no se determinó una causa exacta y no representa una discrepancia significativa frente a los resultados conciliados.

## Acceso readonly y Metabase

Se ejecutó [`scripts/create_readonly_user.sql`](../../scripts/create_readonly_user.sql). Se confirmó `CONNECT` a `energia_ar`, `USAGE` y `SELECT` en `analytics`; sin `CREATE` allí, sin acceso a `metadata`, `staging` ni `core`, y sin `INSERT` en `fact_hourly_demand`. Desde Metabase se visualizaron las siete tablas `dim_date`, `dim_hour`, `dim_province`, `fact_hourly_demand`, `dim_monthly_balance_metric`, `dim_monthly_balance_month` y `fact_monthly_balance`, con registros de ambos modelos de hechos. No se atribuyen a AWS pruebas negativas adicionales.

Se creó la colección compartida `EnergiaAR` con la descripción: “Plataforma de análisis energético de Argentina. Dashboards e indicadores de demanda eléctrica y balance energético basados en datos oficiales de CAMMESA.” La matriz de grupos está en [despliegue](../deployment.md#permisos-de-metabase-verificados). Una integrante de Analistas accedió mediante HTTPS. Una cuenta temporal de Profesores inició sesión en ventana privada y abrió la colección; no vio Bases de datos, consulta SQL, Admin ni controles de creación de la colección. `Nuevo` puede permitir contenido en espacios con escritura, como una colección personal. La colección compartida aún estaba vacía durante esa prueba.

## Pendientes antes de la presentación

Agustina tiene asignada la construcción del dashboard horario de cuatro pestañas (KPIs, Tendencias, Ranking y Segmentación), nueve visualizaciones y filtros globales de año, mes y provincia, usando [las consultas SQL](../dashboard-queries.sql). El servidor, los datos, la conexión y su cuenta están disponibles. Siguen pendientes la visualización de los dashboards terminados, el funcionamiento de filtros, la navegación entre pestañas, comprobar que Profesores no pueden editar dashboards existentes y confirmar que las visualizaciones se guardaron en la colección compartida `EnergiaAR`. No se crearon ni modificaron dashboards en esta tarea.
