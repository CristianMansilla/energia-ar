# EnergiaAR

**Argentine Energy Intelligence Platform** · Proyecto final del Bootcamp Data & Cloud de Devlights · En desarrollo

EnergiaAR es un proyecto colaborativo de ingeniería de datos y analítica del mercado eléctrico argentino. Toma a CAMMESA como fuente principal de información energética y contempla Georef como fuente geográfica complementaria. El equipo desarrolla una plataforma reproducible y trazable que transforma archivos públicos en datos aptos para el análisis.

**Fecha objetivo del MVP:** 14 de diciembre de 2026.

## Objetivo y alcance

El MVP se centra en un flujo funcional de extremo a extremo para la demanda eléctrica horaria por provincia: conservación del archivo original, extracción y validación, auditoría, carga en PostgreSQL, integración geográfica, normalización, modelado analítico, indicadores, dashboard y componentes cloud seleccionados. El flujo completo lleva el Excel original hasta un dashboard de Metabase publicado en una instancia EC2 de AWS.

El proyecto dispone de 23 archivos Excel de CAMMESA (aproximadamente 43,90 MiB), con distintas estructuras y granularidades. Procesarlos todos no es requisito para la primera entrega. Open-Meteo se considera para ampliaciones meteorológicas posteriores al MVP. El alcance y los criterios de entrega se detallan en la [visión general](docs/project-overview.md).

## Estado de la arquitectura

`Bronze → Python → Staging → Core → Data Warehouse → Dashboard`

```mermaid
flowchart LR
    X[Excel CAMMESA] --> P[Pipeline Python 3.12]
    J[JSON Georef] --> P
    subgraph EC2["AWS EC2 · Docker Compose"]
        P --> S[(staging)]
        S --> C[(core)]
        C --> A[(analytics: modelo estrella)]
        M[(metadata)]
        A -->|usuario de solo lectura| MB[Metabase :4000]
    end
    MB --> U[Navegador]
```

Metadata registra fuentes, versiones de archivos y ejecuciones. Bronze conserva los datos originales. Silver reúne las transformaciones y las responsabilidades de Staging y Core; Gold corresponde al Data Warehouse y las estructuras analíticas. Estos nombres describen niveles de procesamiento y no exigen almacenamientos físicos independientes.

| Componente | Estado actual |
| --- | --- |
| Archivo original CAMMESA, Extractor, Loader, Metadata y Staging | Implementados para demanda horaria |
| Catálogo Georef | 24 jurisdicciones cargadas en `core.provinces` |
| Core | `core.province_source_names`, `core.calendar_days` y `core.hourly_demand` (739.200 filas) |
| Data Warehouse (`analytics`) | Modelo estrella: `dim_date`, `dim_hour`, `dim_province` y `fact_hourly_demand`, validado contra Core |
| Dashboard | Metabase con 4 pestañas y filtros de año, mes y provincia; [consultas](docs/dashboard-queries.sql) |
| Infraestructura AWS | EC2 con Docker Compose; [guía de despliegue](docs/deployment.md) |

<!-- TODO(Fiorella): confirmar los estados de Core y analytics después del MERGE 3 (domingo). -->

PostgreSQL organiza los datos en cuatro schemas: `metadata`, `staging`, `core` y `analytics`. Metabase lee solo `analytics`, con un usuario de solo lectura, y es el único servicio expuesto a internet.

La [arquitectura técnica](docs/architecture.md) explica los schemas, las transacciones, el control de concurrencia y las limitaciones actuales.

## Pipeline de referencia

La ingesta de demanda horaria registra el archivo mediante SHA-256, verifica ejecuciones previas, toma un advisory lock por archivo, extrae y valida los registros, y carga en `staging.hourly_demand` mediante PostgreSQL COPY. Una ejecución exitosa de la misma versión y pipeline hace que la siguiente se registre como `SKIPPED`. La carga y el cierre `SUCCESS` comparten transacción; ante un error se revierte la carga y luego se registra `FAILED`.

| Resultado de referencia con datos reales | Valor |
| --- | ---: |
| Filas horarias originales | 33.600 |
| Series provinciales | 22 |
| Observaciones transformadas y cargadas | 739.200 |
| Registros rechazados en la ejecución exitosa | 0 |
| Fechas distintas | 1.400 |
| Período observado | 2023-01-01 a 2026-10-31 |
| Extracción observada | 5,74 segundos |
| Ingesta observada | 10,92 segundos |
| Reprocesamiento omitido | 0,05 segundos |

La segunda ejecución secuencial de la misma versión se omitió sin añadir registros. Estas mediciones corresponden al archivo y entorno local usados en la validación inicial; no se actualizan automáticamente. El [perfilado](docs/data-profiling/hourly-demand-by-province.md) y la [guía de ingesta](docs/ingestion-guide.md) describen las reglas y los pasos de verificación.

## Tecnologías y calidad

El repositorio utiliza Python 3.12, PostgreSQL 17.12, Metabase, Docker Compose, AWS EC2, uv, openpyxl, Psycopg 3, python-dotenv, Ruff, Mypy, Pytest, pytest-cov y GitHub Actions. Las migraciones SQL se versionan en [migrations/](migrations/).

La medición de referencia del 11 de diciembre de 2026 registró **119 pruebas aprobadas** y **98,70 % de cobertura del código Python**. Ruff lint, Ruff format y Mypy también se informaron aprobados en esa medición. Los resultados actuales deben verificarse con los comandos de calidad antes de publicar cambios.

Amazon S3, Apache Airflow, Power BI, Pandas, dbt Core y FastAPI son tecnologías previstas o en evaluación; no forman parte de la implementación actual.

## Primeros pasos

Se requieren Git, uv y Docker con Docker Compose V2. uv instala la versión de Python compatible indicada por el proyecto. Desde PowerShell:

```powershell
git clone https://github.com/CristianMansilla/energia-ar.git
cd energia-ar
uv sync --locked
Copy-Item .env.example .env
docker compose up -d --wait
```

Antes de iniciar PostgreSQL, revisar `.env` y cambiar la contraseña de ejemplo. No sobrescribir un `.env` existente ni incorporarlo a Git. Las migraciones se aplican en orden **antes** de ejecutar el pipeline; el procedimiento usa una transacción por archivo SQL y está en la [guía de instalación](docs/getting-started.md#aplicar-las-migraciones-sql). La guía también explica cómo obtener el Excel original, ejecutar el pipeline y verificar los datos cargados. No se requiere infraestructura AWS para desarrollar en local.

Con las migraciones aplicadas y los archivos originales en `data/bronze/`, el comando único ejecuta el flujo completo, desde la ingesta hasta la validación de `analytics`:

<!-- TODO(Fiorella): completar con el comando único de Cristian después del MERGE 3. -->

```powershell
# comando único (pendiente)
```

## Metabase y despliegue

Metabase muestra el dashboard y lee solo el schema `analytics` con el usuario de solo lectura `energia_ar_readonly`. En local es opcional: para levantarlo, descomentar `COMPOSE_PROFILES=metabase` en `.env`, completar las variables `METABASE_*` y ejecutar `docker compose up -d --wait`. Queda disponible en `http://localhost:4000`. El usuario de solo lectura se crea con `scripts/create_readonly_user.sql`, que toma la contraseña de `POSTGRES_READONLY_PASSWORD`. Las consultas de los gráficos están en [docs/dashboard-queries.sql](docs/dashboard-queries.sql).

La solución se despliega en una instancia EC2 de AWS (Amazon Linux 2023, capa gratuita) con Docker Compose. Solo Metabase queda expuesto, en el puerto 4000; PostgreSQL no tiene puerto público. El paso a paso, los controles de costo y el checklist de baja están en [docs/deployment.md](docs/deployment.md). El link y las credenciales no se publican en el repositorio.

## Documentación

| Documento | Contenido |
| --- | --- |
| [Visión general](docs/project-overview.md) | Problemática, objetivos y alcance del MVP |
| [Arquitectura técnica](docs/architecture.md) | Componentes, modelo de datos, transacciones y evolución |
| [Fuentes de datos](docs/data-sources.md) | Inventario de CAMMESA, Georef y fuentes futuras |
| [Instalación y configuración](docs/getting-started.md) | Entorno local, migraciones, ejecución y consultas de verificación |
| [Guía de contribución](CONTRIBUTING.md) | Organización y estándares del equipo |
| [Flujo de desarrollo](docs/development-workflow.md) | Ramas, commits, Pull Requests y revisión |
| [Guía de ingesta](docs/ingestion-guide.md) | Implementación de nuevos pipelines |
| [Data Profiling de demanda horaria](docs/data-profiling/hourly-demand-by-province.md) | Estructura y calidad del archivo de referencia |
| [Despliegue en AWS](docs/deployment.md) | EC2, Metabase, usuario de solo lectura, costos y checklist de baja |
| [Consultas del dashboard](docs/dashboard-queries.sql) | Las 9 consultas SQL de Metabase y cómo configurarlas |

Recursos: [código fuente](src/energia_ar/) · [migraciones SQL](migrations/) · [pruebas](tests/) · [workflow de CI](.github/workflows/ci.yml) · [configuración del proyecto](pyproject.toml) · [plantilla de entorno](.env.example).

Para comenzar, leer la visión general, configurar el entorno y consultar la guía temática de la tarea asignada.

## Equipo y colaboración

| Persona | Participación en el proyecto |
| --- | --- |
| Cristian Mansilla | Liderazgo y coordinación técnica |
| Joaquín Marcelo Machuca | Ingeniería de datos |
| Milo Tahiel Rodriguez Antorena | Ingeniería de datos |
| Ana Fiorella Arduino de Michielis | Ingeniería de datos |
| Agustina Aylen Solis | Ingeniería de datos |

Cristian inició el proyecto y desarrolló su base técnica inicial. El equipo trabaja mediante ramas por tarea, Pull Requests, revisión de código e integración continua. La estrategia permite desarrollar pipelines independientes para distintos datasets utilizando los componentes compartidos y el pipeline de demanda horaria como referencia. Cristian se encarga actualmente de la integración geográfica con Georef, la normalización de Core y la coordinación del modelo analítico. Las asignaciones individuales de datasets a los demás integrantes todavía no están confirmadas. La integración hacia Core, el Data Warehouse y las visualizaciones se coordina centralmente.

## Próximos hitos y límites actuales

Las próximas etapas son: otros datasets de CAMMESA (generación, precios, importación y exportación), datos climáticos para relacionar temperatura y demanda, actualización automática y orquestación de cargas, un mapa de provincias en el dashboard, dominio propio con HTTPS y almacenamiento de los archivos originales en Amazon S3. La protección automática de `main` está pendiente de configuración.

La idempotencia se verificó mediante ejecuciones secuenciales; faltan pruebas específicas de concurrencia y recuperación de ejecuciones abandonadas. Tampoco existe un gestor automático de versiones de migraciones. El [roadmap y las limitaciones](docs/architecture.md#limitaciones-actuales-y-evolución-técnica) ofrecen el detalle técnico.

La cuenta de AWS usa un usuario IAM con MFA y un Zero-Spend Budget. Las alertas no bloquean automáticamente el consumo, por eso la [guía de despliegue](docs/deployment.md) incluye las reglas de costo y el checklist de baja. Los secretos y archivos originales permanecen fuera de Git; antes de redistribuir datos o publicar derivados se verifican las condiciones de uso de cada fuente.

EnergiaAR es un proyecto académico independiente y no una plataforma oficial de CAMMESA, Georef u otros proveedores.

## Fuentes oficiales

- [CAMMESA](https://cammesaweb.cammesa.com/)
- [Georef Argentina](https://www.argentina.gob.ar/georef)
- [Open-Meteo](https://open-meteo.com/)
