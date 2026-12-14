# Validación local de infraestructura — Smoke Test

**Fecha de ejecución:** 13 de diciembre de 2026. **Responsable:** Cristian Mansilla. Este documento registra los resultados de la validación manual comunicada por Cristian; no representa una nueva ejecución de pruebas durante esta actualización documental.

## Objetivo y alcance

Se comprobó el recorrido desde una base vacía y los archivos Bronze hasta una visualización funcional en Metabase, en un proyecto Docker Compose local aislado. La revisión abarcó configuración, migraciones, ingesta real, los dos modelos Analytics, conciliaciones, permisos readonly, conectividad, reinicio y consumo puntual de recursos. El despliegue posterior de EC2 tiene [validación propia](aws-deployment-validation.md); las mediciones de este documento corresponden sólo al entorno local.

## Entorno aislado

| Componente | Entorno observado |
| --- | --- |
| Anfitrión | Windows; PowerShell integrada en Visual Studio Code |
| Docker | Desktop 4.101.0; Engine 29.10.1; Compose 5.8.1; Linux amd64 |
| Recursos disponibles para Docker | 8 CPU; aproximadamente 7,61 GiB de memoria |
| Imágenes | `postgres:17.12`; `metabase/metabase:v0.64.11.2` |
| Proyecto Compose | `energia-ar-smoke` |
| Base EnergiaAR | `energia_ar_smoke_test` |
| JVM Metabase | `-Xmx768m` |

El PostgreSQL principal de desarrollo usaba `127.0.0.1:5432`; el del smoke test, `127.0.0.1:55432`; Metabase del smoke test, `127.0.0.1:4400`. Dentro de la red Compose, PostgreSQL atendía en 5432 y Metabase en 3000. `metabase-db` no publicaba un puerto al anfitrión. El volumen principal `energia-ar_postgres_data` permaneció separado de `energia-ar-smoke_postgres_data` y `energia-ar-smoke_metabase_db_data`. El nombre de proyecto, los puertos y los volúmenes independientes evitaron interferir con la base de desarrollo.

## Configuración y arranque

`docker compose config --quiet` pasó con y sin el perfil `metabase`; se detectaron `postgres`, `metabase-db` y `metabase`. `.env` estaba ignorado y no versionado en el estado comprobado. Las credenciales de prueba y la clave de cifrado se suministraron mediante variables temporales de PowerShell, con valores aleatorios distintos de los de desarrollo. Esta comprobación no auditó todo el historial de Git.

Se descargaron las dos imágenes. Docker informó 829 MB de contenido y 1,92 GB de espacio en disco para Metabase. La primera descarga se interrumpió con `unexpected EOF` y un fallo temporal de resolución DNS de `registry-1.docker.io`; terminó después de recuperar la conectividad y repetir `docker pull`. Fue una incidencia de red local, sin evidencia de un defecto de EnergiaAR.

El proyecto arrancó con `docker compose -p energia-ar-smoke --profile metabase up -d --pull never`. Los tres servicios terminaron `healthy`; `GET /api/health` devolvió `status: ok` y se abrió el asistente inicial en `localhost:4400`. Metabase informó 41,2 segundos de inicialización y aproximadamente un minuto de tiempo total de JVM.

## Base vacía, migraciones y fuentes

Antes de aplicar las migraciones, la base de prueba no tenía tablas de los schemas del proyecto. Se aplicaron en orden las migraciones **0001–0010**. El resultado fueron **17 tablas** en cuatro schemas:

| Schema | Tablas |
| --- | --- |
| `metadata` (3) | `data_sources`, `ingestion_runs`, `source_files` |
| `staging` (2) | `hourly_demand`, `monthly_balance_values` |
| `core` (5) | `provinces`, `province_aliases`, `hourly_demand`, `monthly_balance_metrics`, `monthly_balance_values` |
| `analytics` (7) | `dim_date`, `dim_hour`, `dim_province`, `fact_hourly_demand`, `dim_monthly_balance_month`, `dim_monthly_balance_metric`, `fact_monthly_balance` |

Se utilizaron los originales locales `data/bronze/georef/json/provincias.json`, `data/bronze/cammesa/excel/Demanda Horaria por Provincia.xlsx` y `data/bronze/cammesa/excel/Balance Mensual.xlsx`. Los archivos Bronze no están versionados en Git.

## Cargas y conciliaciones

| Etapa | Ejecución observada | Resultado |
| --- | --- | --- |
| Demanda horaria hasta Core | `uv run --locked python scripts/run_pipeline.py` | Georef `SUCCESS` (run 1, 24 jurisdicciones); CAMMESA `SUCCESS` (run 2, 739.200 Staging); 22 alias; 739.200 Core seleccionados y afectados; 0 sin cambios. Primera carga: 30,07 s informados por el pipeline. |
| Analytics horario | `sql/analytics/load_star_schema.sql` | 1.400 fechas, 24 horas, 24 jurisdicciones y 739.200 hechos. Aproximadamente 41,47 s observados en terminal. |
| Conciliación horaria | `sql/analytics/validate_analytics.sql` | `Analytics reconciliation passed`; 739.200 filas y suma exacta de **542214087.42600001686681823 MWh** en Core y Analytics. Aproximadamente 1 s observado. |
| Balance Mensual hasta Core | `uv run --locked python scripts/run_monthly_balance_pipeline.py --file "data/bronze/cammesa/excel/Balance Mensual.xlsx"` | `SUCCESS` (run 3); 598 celdas Staging; 11 métricas Core; 506 observaciones seleccionadas y afectadas; 0 sin cambios. 6,65 s informados por el pipeline. |
| Analytics mensual | `uv run --locked python scripts/run_monthly_balance_analytics.py` | 46 meses, 11 métricas y 506 hechos para 506 observaciones Core. Aproximadamente 0,64 s observado en terminal. |

Georef enumera 24 jurisdicciones; el Excel horario contiene 22 series territoriales independientes. Las jurisdicciones sin observaciones no se trataron como demanda cero y estos datos no acreditan una cobertura geográfica adicional.

La ejecución de `sql/monthly_balance/validate.sql` informó 506 registros Core y 506 hechos, 46 meses, 11 métricas y 506 componentes de la versión Staging seleccionada. `missing_core_rows`, `wrong_core_rows`, `staging_core_mismatches`, `core_analytics_mismatches`, `missing_side_months` y `duplicate_fact_keys` fueron **0**. Hubo 92 combinaciones mes/lado; `max_core_fact_delta_gwh` fue **0** y `max_stage_total_delta_gwh` fue **0.00000000000301**. Esta última es una diferencia residual pequeña frente a totales del Excel; el extractor acepta diferencias de hasta `0.000001 GWh`, según `TOTAL_TOLERANCE` en el [código](../../src/energia_ar/ingestion/cammesa/monthly_balance.py). No se afirma que todas las diferencias numéricas sean exactamente cero.

## Usuario readonly y Metabase

Se ejecutó `scripts/create_readonly_user.sql` para `energia_ar_readonly`. Los privilegios efectivos fueron: `CONNECT` y `USAGE` de `analytics` verdaderos; `CREATE` en `analytics` y `USAGE` de `metadata`, `staging` y `core` falsos. Desde `metabase-db`, sobre la red interna y con autenticación readonly, se leyeron 739.200 hechos horarios y 506 mensuales. La lectura de `core.provinces` devolvió `permission denied for schema core`; `default_transaction_read_only` estaba en `on`. Los permisos `INSERT`, `UPDATE` y `DELETE` comprobados sobre hechos horarios fueron falsos, al igual que los permisos de escritura comprobados sobre hechos mensuales. No se ejecutaron escrituras para probarlo.

Las identidades tienen funciones distintas: el administrador de **Metabase** gestiona la aplicación; el administrador de **PostgreSQL EnergiaAR** aplica migraciones y cargas; `energia_ar_readonly` consulta únicamente Analytics; el usuario de **metabase-db** pertenece a la base interna donde Metabase guarda configuración, usuarios y preguntas.

La conexión en Metabase se configuró como **EnergiaAR - Smoke Test**, PostgreSQL en `postgres:5432`, base `energia_ar_smoke_test`, usuario `energia_ar_readonly` y sólo schema `analytics`. SSL y túnel SSH quedaron desactivados para esta conexión local dentro de Docker; eso no valida una conexión pública segura. Metabase detectó las siete tablas Analytics. Una consulta de conteo sobre ambos hechos devolvió 739.200 y 506 en 207 ms. Otra consulta agrupó la demanda por provincia mediante `fact_hourly_demand` y `dim_province`: 22 filas en 376 ms, visualizadas como barras. Valores observados en GWh: Buenos Aires 266928,72; Santa Fe 49110,21; Córdoba 41335,57; Mendoza 22696,90; Corrientes 11822,57. La pregunta se guardó en la colección EnergiaAR como **Demanda eléctrica por provincia - Smoke Test**. Es una visualización funcional de prueba, no el dashboard definitivo. Los tiempos son observaciones locales, no un benchmark ni una promesa para AWS.

## Reinicio y recursos

Se reiniciaron los tres servicios existentes con `docker compose -p energia-ar-smoke --profile metabase restart`. Durante el arranque, `/api/health` respondió temporalmente de forma incompleta y luego `status: initializing`; finalmente devolvió `status: ok`. Los tres servicios quedaron `healthy`, la pregunta guardada siguió disponible y los datos y la visualización pudieron consultarse nuevamente. Esto prueba persistencia ante ese reinicio; no prueba recreación completa ni recuperación desde backup.

| Servicio del smoke test | CPU puntual | Memoria puntual |
| --- | ---: | ---: |
| Metabase | 2,57 % | 1,213 GiB |
| `metabase-db` | 0,00 % | 83,56 MiB |
| PostgreSQL EnergiaAR | 0,45 % | 23,65 MiB |

El consumo conjunto aproximado fue **1,32 GiB**. Metabase registró `OOMKilled=false`, `RestartCount=0` y `running`. El PostgreSQL principal, independiente, consumía 172,30 MiB y **no** integra ese total. Frente a 2 GiB quedarían unos 699 MiB teóricos antes del sistema operativo, Docker, otros procesos y picos. `-Xmx768m` limita el heap de Java, no el proceso completo. Docker local disponía de unos 7,61 GiB: esta medición **no valida** capacidad ni estabilidad de una instancia `t3.small`. En EC2 se midieron recursos puntuales por separado; ver [validación AWS](aws-deployment-validation.md). Esta prueba local no demuestra capacidad de ninguna clase de instancia.

## Conclusión y límites

La **validación funcional local** resultó satisfactoria: se comprobó el recorrido desde Bronze hasta una visualización real en Metabase, con ambos modelos Analytics, conciliación, acceso readonly y persistencia después del reinicio. Al cierre de esta prueba local seguían pendientes la capacidad bajo carga y los dashboards definitivos. Posteriormente se desplegó y [validó en AWS](aws-deployment-validation.md) el dashboard horario y el acceso de Profesores, con hallazgos funcionales aún abiertos. No se asigna un porcentaje formal de aprobación al smoke test porque no existe una matriz de casos previa.
