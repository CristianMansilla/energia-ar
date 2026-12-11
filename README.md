# EnergiaAR

**Argentine Energy Intelligence Platform** · Proyecto final del Bootcamp Data & Cloud de Devlights · En desarrollo

EnergiaAR es un proyecto colaborativo de ingeniería de datos y analítica del mercado eléctrico argentino. Toma a CAMMESA como fuente principal de información energética y contempla Georef como fuente geográfica complementaria. El equipo desarrolla una plataforma reproducible y trazable que transforma archivos públicos en datos aptos para el análisis.

**Fecha objetivo del MVP:** 14 de diciembre de 2026.

## Objetivo y alcance

El MVP se centra en un flujo funcional de extremo a extremo para la demanda eléctrica horaria por provincia: conservación del archivo original, extracción y validación, auditoría, carga en PostgreSQL, integración geográfica, normalización, modelado analítico, indicadores, dashboard y componentes cloud seleccionados. El flujo de ingesta hasta Staging está implementado y se validó con datos reales; las etapas posteriores permanecen pendientes.

El proyecto dispone de 23 archivos Excel de CAMMESA (aproximadamente 43,90 MiB), con distintas estructuras y granularidades. Procesarlos todos no es requisito para la primera entrega. Open-Meteo se considera para ampliaciones meteorológicas posteriores al MVP. El alcance y los criterios de entrega se detallan en la [visión general](docs/project-overview.md).

## Estado de la arquitectura

`Bronze → Python → Staging → Core → Data Warehouse → Dashboard`

Metadata registra fuentes, versiones de archivos y ejecuciones. Bronze conserva los datos originales. Silver reúne las transformaciones y las responsabilidades de Staging y Core; Gold corresponde al Data Warehouse y las estructuras analíticas. Estos nombres describen niveles de procesamiento y no exigen almacenamientos físicos independientes.

| Componente | Estado actual |
| --- | --- |
| Archivo original CAMMESA, Extractor, Loader, Metadata y Staging | Implementados para demanda horaria |
| Catálogo Georef | Respaldo JSON disponible; ingesta pendiente |
| `core.provinces` | Tabla creada; catálogo aún no cargado |
| Transformación hacia Core, Data Warehouse y dashboard | Pendientes del MVP |
| Infraestructura AWS | Planificada; sin servicios aprovisionados en el repositorio |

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

El repositorio utiliza Python 3.12, PostgreSQL 17.12, Docker Compose, uv, openpyxl, Psycopg 3, python-dotenv, Ruff, Mypy, Pytest, pytest-cov y GitHub Actions. Las migraciones SQL se versionan en [migrations/](migrations/).

La medición de referencia del 11 de diciembre de 2026 registró **119 pruebas aprobadas** y **98,70 % de cobertura del código Python**. Ruff lint, Ruff format y Mypy también se informaron aprobados en esa medición. Los resultados actuales deben verificarse con los comandos de calidad antes de publicar cambios.

AWS, Amazon S3, Apache Airflow, Power BI, Pandas, dbt Core y FastAPI son tecnologías previstas o en evaluación; no forman parte de la implementación actual.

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

El MVP contempla la ingesta del catálogo Georef, la transformación hacia Core, el Data Warehouse, los indicadores, el dashboard y la integración cloud seleccionada. La protección automática de `main` está pendiente de configuración. La automatización de actualizaciones, la orquestación avanzada, la información meteorológica y la incorporación extensiva de datasets corresponden a ampliaciones posteriores.

La idempotencia se verificó mediante ejecuciones secuenciales; faltan pruebas específicas de concurrencia y recuperación de ejecuciones abandonadas. Tampoco existe un gestor automático de versiones de migraciones. El [roadmap y las limitaciones](docs/architecture.md#limitaciones-actuales-y-evolución-técnica) ofrecen el detalle técnico.

Antes de aprovisionar AWS, el equipo contempla configurar AWS Budgets, incluido Zero-Spend Budget y, cuando corresponda, alertas de gasto proyectado. Las alertas no bloquean automáticamente el consumo. Los secretos y archivos originales permanecen fuera de Git; antes de redistribuir datos o publicar derivados se verifican las condiciones de uso de cada fuente.

EnergiaAR es un proyecto académico independiente y no una plataforma oficial de CAMMESA, Georef u otros proveedores.

## Fuentes oficiales

- [CAMMESA](https://cammesaweb.cammesa.com/)
- [Georef Argentina](https://www.argentina.gob.ar/georef)
- [Open-Meteo](https://open-meteo.com/)
