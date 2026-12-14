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

Se creó la colección compartida `EnergiaAR` con la descripción: “Plataforma de análisis energético de Argentina. Dashboards e indicadores de demanda eléctrica y balance energético basados en datos oficiales de CAMMESA.” La matriz de grupos está en [despliegue](../deployment.md#permisos-de-metabase-verificados). El grupo de Metabase `EnergiaAR - Profesores` es distinto del rol PostgreSQL `energia_ar_readonly`: el primero controla acciones en la interfaz; el segundo limita la conexión de datos a `analytics`.

## Validación funcional del dashboard

Agustina Solis implementó en Metabase, sobre EC2, el [dashboard Demanda eléctrica por provincia](https://energia-ar.duckdns.org/dashboard/2-demanda-electrica-por-provincia) y lo guardó en la colección compartida `EnergiaAR`. Usa hechos de **demanda horaria provincial**; las tarjetas que agrupan por mes no usan el dataset independiente de Balance Mensual. Tiene cuatro pestañas: KPIs, Tendencias, Ranking y Segmentación, y nueve visualizaciones:

| Nº | Visualización | Unidad o presentación |
| ---: | --- | --- |
| 1 | Demanda total | GWh |
| 2 | Hora pico | MWh |
| 3 | Demanda promedio diaria | MWh |
| 4 | Demanda mensual por año | GWh |
| 5 | Perfil horario promedio | MWh |
| 6 | Demanda por provincia | GWh |
| 7 | Participación en la demanda total | % |
| 8 | Día hábil vs fin de semana | MWh por hora |
| 9 | Demanda promedio por día y hora | MWh |

Los filtros globales previstos son año, mes y provincia. La revisión manual observó cambios en los resultados al usar filtros de KPIs, Tendencias y Ranking. No aparecieron en Segmentación; ver hallazgos. La cobertura del archivo es de enero de 2023 a octubre de 2026. Georef contiene 24 jurisdicciones, mientras el Excel CAMMESA ofrece 22 series provinciales diferenciadas; una dimensión con 24 filas no implica 24 provincias con hechos horarios.

| Comprobación manual del 14/12/2026 | Resultado observado |
| --- | --- |
| Acceso HTTPS y autenticación de Profesores en ventana privada | Correctos |
| Acceso de Agustina desde otra computadora | Correcto |
| Colección compartida EnergiaAR | Accesible para Profesores |
| Cuatro pestañas y nueve preguntas | Visibles |
| Preguntas guardadas | Indicador “Solo lectura” visible |
| Creación de consultas SQL y administración de la colección | Restringidas para Profesores en la prueba manual |
| Filtros en KPIs, Tendencias y Ranking | Produjeron cambios visibles en resultados |

El grupo Profesores puede consultar dashboards y preguntas guardadas y usar los filtros disponibles. No tiene permisos para crear consultas SQL, editar la colección compartida ni administrar Metabase. La interfaz puede ofrecer creación de dashboards o documentos en espacios donde tenga escritura, como una colección personal; la prueba no demuestra una prohibición global de crear contenido.

| Resultado sin filtros | Valor observado |
| --- | ---: |
| Demanda total | Aproximadamente 542.214,1 GWh |
| Demanda promedio diaria | 387.295,8 MWh |
| Ranking provincial | 22 filas |
| Tendencia mensual | 46 filas |
| Perfil horario | 24 filas |

Estos valores son observaciones de la interfaz, no una nueva ejecución de los pipelines. La demanda total en GWh es compatible, por redondeo, con la suma conciliada de 542214087.42600001686681823 MWh; no valida por sí sola las demás tarjetas.

## Hallazgos pendientes de corrección

**Funcionales, detectados manualmente:**

- El KPI **Hora pico** mostró el mismo número que Demanda total pese a usar otra unidad. Revisar la consulta o configuración de esa tarjeta; no dar por válido el indicador.
- Los filtros globales no aparecieron en **Segmentación**. Vincularlos a sus dos visualizaciones y volver a comprobar los resultados.
- Participación en la demanda total mostró **100 %** al elegir una sola provincia. Confirmar si el denominador representa la demanda nacional o sólo la selección filtrada.

**Presentación, detectados manualmente:**

- El filtro muestra `Anio` en lugar de “Año”; algunas etiquetas carecen de tildes.
- Algunos ejes muestran nombres técnicos: `etiqueta_hora`, `nombre_mes`, `demanda_gwh`, `demanda_promedio_mwh`, `porcentaje` y `franja`.
- El ranking agrupa provincias bajo `Other (9)`.
- El año aparece con separador de miles, por ejemplo `2,023`.

Agustina tiene asignadas las correcciones en Metabase. Esta documentación no modifica consultas ni tarjetas. Una nueva validación debe comprobar cada hallazgo antes de marcarlo resuelto. Por esos resultados, la validación funcional completa del dashboard **sigue pendiente**.
