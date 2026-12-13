# EnergiaAR — Arquitectura técnica

Esta guía describe el modelo implementado y el objetivo del MVP al 13 de diciembre de 2026. CAMMESA aporta demanda energética; Georef aporta códigos y nombres geográficos. El [catálogo de fuentes](data-sources.md) mantiene las rutas y coberturas observadas.

## Flujo implementado y objetivo

`Bronze → Extractores Python → Metadata / Staging → Core → Analytics → Metabase → AWS` es el recorrido objetivo. Hasta **Core** existe un comando ejecutable y validado con datos reales. Las tablas de Analytics existen, pero su carga y conciliación no figuran publicadas en esta revisión; las consultas SQL del dashboard existen, mientras que el dashboard y EC2 no son verificables desde Git.

`Bronze` conserva los archivos originales. `Silver` comprende validación, Staging y normalización Core. `Gold` corresponde al esquema estrella y los indicadores. Los nombres de capas no exigen tres almacenamientos físicos separados.

```mermaid
flowchart LR
    X[CAMMESA XLSX] --> IC[Ingesta CAMMESA]
    G[Georef JSON] --> IG[Ingesta Georef]
    IC --> S[(staging.hourly_demand)]
    IC --> M[(metadata)]
    IG --> P[(core.provinces)]
    IG --> M
    S --> T[Equivalencias y transformación]
    P --> T
    T --> C[(core.hourly_demand)]
    C -. carga pendiente .-> A[(analytics: esquema estrella)]
    A -. consultas disponibles .-> D[Dashboard Metabase pendiente]
    D -. despliegue por verificar .-> W[AWS EC2]
```

## Modelo físico de PostgreSQL

Las migraciones 0001–0008 crean cuatro schemas: `metadata`, `staging`, `core` y `analytics`. Las migraciones se aplican en orden y no existe un gestor automático que registre versiones aplicadas. `core.provinces` es una tabla real, no una dimensión del esquema estrella; `analytics.dim_province` es la dimensión desnormalizada.

| Tabla | Clave física y granularidad | Relaciones y restricciones principales |
| --- | --- | --- |
| `metadata.data_sources` | `source_id BIGINT` identity PK; una fuente | `source_code` único; `source_name` obligatorio |
| `metadata.source_files` | `file_id BIGINT` identity PK; una versión registrada | FK `source_id`; `UNIQUE(source_id, file_name, sha256)`; hash de 64 caracteres hexadecimales; tamaño no negativo |
| `metadata.ingestion_runs` | `run_id BIGINT` identity PK; una ejecución | FK `file_id`; estados `RUNNING/SUCCESS/FAILED/SKIPPED`; contadores no negativos; `finished_at` coherente con el estado |
| `staging.hourly_demand` | `staging_id BIGINT` identity PK; una serie provincial por fecha y hora de una ejecución | FK `run_id`; `UNIQUE(run_id, reporting_date, reporting_hour, province_name)`; hora 1–24 y demanda no negativa y finita |
| `core.provinces` | `province_id SMALLINT` identity PK; una jurisdicción | `province_code` y `province_name` únicos y no vacíos |
| `core.province_aliases` | `province_alias_id BIGINT` identity PK; nombre de una fuente para una jurisdicción | FK `source_id` a Metadata y FK `province_code` a Provinces; `UNIQUE(source_id, source_province_name)` |
| `core.hourly_demand` | `hourly_demand_id BIGINT` identity PK; una provincia, fecha y hora | FK `province_id` y FK `staging_id`; `UNIQUE(province_id, reporting_date, reporting_hour)` y `UNIQUE(staging_id)`; hora 1–24; MWh no negativos y finitos |

`core.hourly_demand` almacena `reporting_date DATE`, `reporting_hour SMALLINT`, `demand_mwh NUMERIC`, `staging_id BIGINT` y marcas `created_at/updated_at TIMESTAMPTZ`. No tiene `run_id` directo ni una FK a calendario. `staging_id` permite seguir cada observación hacia la ejecución, el archivo y la fuente.

```mermaid
erDiagram
    DATA_SOURCES ||--o{ SOURCE_FILES : source_id
    SOURCE_FILES ||--o{ INGESTION_RUNS : file_id
    INGESTION_RUNS ||--o{ STAGING_HOURLY_DEMAND : run_id
    DATA_SOURCES ||--o{ PROVINCE_ALIASES : source_id
    PROVINCES ||--o{ PROVINCE_ALIASES : province_code
    PROVINCES ||--o{ CORE_HOURLY_DEMAND : province_id
    STAGING_HOURLY_DEMAND ||--o| CORE_HOURLY_DEMAND : staging_id
```

Los nombres del diagrama representan las tablas con sus schemas descritos en la tabla anterior. Una **primary key** identifica físicamente una fila; las **foreign keys** imponen sus relaciones. `hourly_demand_id` es una clave sustituta; `(province_id, reporting_date, reporting_hour)` es la clave natural de la observación y una restricción de unicidad, **no** la PK física. La granularidad es una jurisdicción, una fecha y una hora de CAMMESA. El linaje es `core.hourly_demand.staging_id → staging.hourly_demand.run_id → metadata.ingestion_runs.file_id → metadata.source_files.source_id → metadata.data_sources`.

## Ingesta, transacciones e idempotencia

Los extractores validan archivos originales sin modificarlos. CAMMESA valida encabezados, fecha, hora 1–24, valores numéricos finitos y no negativos, unicidad de fecha/hora por archivo y diferencia absoluta de hasta 0,01 MWh entre la suma provincial y el total informado. El total se concilia pero no se carga como provincia. El Loader escribe las 22 observaciones de cada fila horaria mediante PostgreSQL COPY. Georef valida 24 códigos de dos dígitos y nombres únicos, además de los metadatos del JSON; su Loader inserta o actualiza `core.provinces`.

CAMMESA se abre con `openpyxl` en modo `read_only` y emite observaciones mediante un generador; la detección de fechas y horas duplicadas conserva claves auxiliares en memoria, por lo que el consumo no es estrictamente constante. Los valores se representan con `Decimal` en Python y `NUMERIC` en PostgreSQL, sin redondeo arbitrario durante la carga. La hora reportada 24 se conserva como 24: convertirla a 00:00 o a un timestamp requiere confirmar antes la semántica del intervalo de CAMMESA. Los originales deben permanecer inmutables durante el cálculo del hash y la ingesta para que el linaje represente los bytes procesados.

`metadata.source_files` identifica cada versión por fuente, nombre y SHA-256. El Run Manager crea `RUNNING`, `SUCCESS`, `FAILED` o `SKIPPED`. Una ejecución `SUCCESS` de la misma versión y pipeline hace que la siguiente se omita. La ingesta CAMMESA usa un advisory lock por `file_id`; Georef serializa la actualización del catálogo con un lock compartido específico. La evidencia de idempotencia con datos reales es secuencial; no equivale a una prueba de concurrencia exhaustiva.

Cada pipeline confirma el registro de `RUNNING` antes de la carga. La carga y el cierre `SUCCESS` comparten transacción. Ante error se revierte la carga, luego se registra `FAILED` en una transacción separada y se propaga la excepción. El flujo es *fail fast*: `rows_rejected=0` no demuestra que no ocurrió un error de validación. `rows_read` de CAMMESA cuenta observaciones provinciales emitidas, no filas físicas del Excel. No existe cuarentena independiente de registros rechazados.

## Geografía y normalización Core

El catálogo Georef tiene 24 jurisdicciones; el Excel CAMMESA contiene 22 series provinciales. `core.province_aliases` resuelve los 22 nombres de CAMMESA mediante códigos oficiales, sin crear observaciones para las jurisdicciones ausentes. El nombre original se conserva en Staging. La equivalencia de Buenos Aires con CABA no se infiere sin evidencia de la fuente.

La ingesta publicada lee un JSON local de Georef. La descarga automática desde la API sigue pendiente: el diseño prevé tiempo de espera, validación de la respuesta y un snapshot versionado en Bronze. Ante una falla de red no debería sobrescribirse el último archivo validado; el uso de ese respaldo tendría que registrar su origen y antigüedad.

`transform_hourly_demand` toma únicamente ejecuciones `SUCCESS` de CAMMESA y del pipeline `cammesa_hourly_demand`. Rechaza nombres sin equivalencia y duplicados canónicos dentro de una ejecución. Selecciona una observación por provincia, fecha y hora ordenando `finished_at DESC, run_id DESC, staging_id DESC`. Así, una nueva versión sólo reemplaza las observaciones que contiene y se preserva el resto del historial. Usa tablas temporales y `INSERT ... ON CONFLICT DO UPDATE` con condición `IS DISTINCT FROM`, de modo que evita escrituras idénticas. La transformación bloquea `core.hourly_demand` en `SHARE ROW EXCLUSIVE` y se ejecuta dentro de transacción.

El [comando de orquestación](../scripts/run_pipeline.py) comprueba los dos archivos y PostgreSQL, ingiere Georef, ingiere CAMMESA, carga equivalencias y transforma Core. Las dos últimas etapas comparten la transacción de su conexión. El comando **no** aplica migraciones, no carga Analytics, no valida Core contra Analytics y no se ejecuta periódicamente. Recibe `--georef-file` y `--cammesa-file`; las rutas predeterminadas se resuelven desde la raíz del proyecto. La [guía de instalación](getting-started.md) explica su uso.

## Esquema estrella de Analytics

La migración [0008](../migrations/0008_create_analytics_star_schema.sql) crea tablas persistentes mediante `CREATE TABLE IF NOT EXISTS`. El evento medido es demanda en MWh por jurisdicción, fecha y hora. La tabla de hechos conserva claves dimensionales y `demand_mwh NUMERIC` no negativo y finito; no guarda el pico como métrica sumable.

| Tabla | Clave primaria | Atributos y relaciones |
| --- | --- | --- |
| `analytics.dim_date` | `date_key INTEGER` (YYYYMMDD) | `full_date` único; año, trimestre, mes, nombres, día, `day_of_week` 1–7, `is_weekend`, `season` |
| `analytics.dim_hour` | `hour_key SMALLINT` | `reporting_hour` 1–24 y `hour_label` únicos; `time_band` obligatorio |
| `analytics.dim_province` | `province_key SMALLINT` | código y nombre oficial únicos; `cammesa_name` opcional; clave alineada con `core.provinces.province_id` |
| `analytics.fact_hourly_demand` | `(date_key, hour_key, province_key)` | Tres FK a dimensiones; `demand_mwh` no negativo y finito |

`season` usa estaciones del hemisferio sur: verano (diciembre–febrero), otoño (marzo–mayo), invierno (junio–agosto) y primavera (septiembre–noviembre). `time_band` es la columna de franja horaria, no `day_period`. `is_weekend` distingue sábado y domingo; no implementa feriados ni un concepto completo de día hábil. La dimensión provincial puede incluir jurisdicciones sin hechos; eso no crea demanda cero.

La desnormalización precalcula atributos de fecha/hora y reúne nombres oficiales y de CAMMESA en dimensiones para simplificar agrupaciones. La **estructura** está implementada, pero en esta revisión no existe `sql/analytics/` ni scripts publicados para poblarla o conciliar Core–Analytics. Las nueve [consultas del dashboard](dashboard-queries.sql) dependen de esos datos. La igualdad de Core y Analytics y el dashboard construido siguen pendientes de validación.

## Dashboard y preguntas de negocio

Las nueve consultas se organizan en KPIs, Tendencias, Ranking y Segmentación: demanda total; hora pico con fecha y hora; promedio diario; evolución mensual por año; perfil horario; ranking y participación provincial; comparación entre semana y fin de semana; y matriz de día/hora. Año, mes y provincia son filtros previstos. La suma de MWh se convierte a GWh dividiendo por 1000. El pico de demanda **horaria** es el máximo de la suma provincial por fecha y hora; no la suma de los máximos provinciales. Es energía en el intervalo reportado, no una medición de potencia MW. Las 22 series no prueban cobertura nacional completa. El año 2026 termina en octubre en este archivo. Las consultas están versionadas; su ejecución en Metabase y las visualizaciones no se verifican desde Git.

## Infraestructura y seguridad

[Compose](../compose.yaml) define `postgres:17.12` como servicio principal. El perfil opcional `metabase` añade `metabase-db` (PostgreSQL 17.12 para usuarios y configuración) y `metabase/metabase:v0.64.11.2`. Incluye healthchecks y volúmenes separados. PostgreSQL sólo publica 5432 en `127.0.0.1` del host; Metabase publica el puerto configurable 4000, por defecto también en `127.0.0.1`. `JAVA_OPTS=-Xmx768m` limita el heap, no toda la memoria del proceso.

El [script de solo lectura](../scripts/create_readonly_user.sql) crea o actualiza `energia_ar_readonly` tomando la contraseña del entorno. Otorga `CONNECT`, `USAGE` y `SELECT` en Analytics, más privilegios predeterminados para tablas futuras del rol creador; revoca acceso a Metadata, Staging y Core. Está definido, pero su ejecución en cada entorno y los permisos efectivos deben comprobarse. La [guía de despliegue](deployment.md) describe EC2, Amazon Linux 2023, IAM con MFA, Security Groups, SSH restringido y Budgets. Git no verifica una instancia, dashboard público ni acceso de docentes.

El despliegue previsto expone Metabase por **HTTP** si se sigue esa guía; restringir el acceso administrativo y PostgreSQL no cifra el tráfico del navegador. Antes de aprovisionar, verificar elegibilidad, créditos y precios de la cuenta, y crear Zero-Spend Budget con avisos de gastos reales y, cuando AWS lo permita, previstos. Las alertas no detienen automáticamente el gasto. Contraseñas, `.env`, claves `.pem` y archivos originales no se publican en Git.

## Requisitos académicos y límites del modelo

El informe original exige tercera forma normal y dos relaciones N:N: fuentes–provincias y provincias–días. `core.province_aliases` relaciona fuentes con jurisdicciones mediante dos FK y conserva el nombre utilizado por la fuente; puede verse como tabla asociativa para fuentes–provincias. `core.hourly_demand` representa observaciones de muchas provincias en muchas fechas, **pero no hay tabla `core.calendar_days` ni FK de la fecha hacia una entidad de calendario en Core**. Por lo tanto, la segunda relación N:N física descrita en el informe original no está implementada tal como fue diseñada. La existencia de `analytics.dim_date` no la reemplaza en el modelo Core. La necesidad académica de esa relación debe resolverse o explicarse con el equipo docente; posibles opciones son añadir una entidad de calendario y FK en una migración futura, o acordar que la relación observacional actual satisface el criterio conceptual. No se cambia el modelo en esta auditoría.

Las pruebas de concurrencia entre procesos, la recuperación de ejecuciones `RUNNING` abandonadas y un gestor de migraciones con historial y checksums siguen pendientes. El mapeo de 22 nombres geográficos está fijado en código y requiere revisión si cambia la fuente. El comando manual no es un scheduler. La estructura Analytics sin población ni validación no completa aún el flujo vertical del MVP.

También quedan por definir una política de precisión de negocio y la interpretación temporal de la hora 24 para indicadores que requieran timestamps. La detección sistemática de períodos faltantes, la cuarentena de registros inválidos, las actualizaciones programadas y el monitoreo centralizado son posibles mejoras posteriores; no forman parte del flujo publicado.
