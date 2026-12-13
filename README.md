# EnergiaAR

**Plataforma de ingeniería de datos para la demanda eléctrica argentina** · Proyecto final del Bootcamp 5.0 Data & Cloud de Devlights · MVP en desarrollo (entrega: 14 de diciembre de 2026).

EnergiaAR transforma el Excel de demanda horaria por provincia de CAMMESA en datos trazables para análisis. Integra el catálogo oficial de jurisdicciones de Georef, normaliza las observaciones en PostgreSQL y contempla un modelo estrella, un dashboard en Metabase y despliegue en AWS para completar el MVP.

## Alcance y estado

El MVP utiliza **un dataset energético principal**: 33.600 filas horarias × 22 series provinciales = 739.200 observaciones, del 2023-01-01 al 2026-10-31. CAMMESA es la fuente energética; Georef aporta 24 jurisdicciones oficiales y 22 equivalencias para los nombres presentes en el Excel. Las jurisdicciones sin observaciones no se interpretan como demanda cero. Los otros 22 Excel de CAMMESA, el clima y las cargas programadas quedan fuera de la entrega mínima. Ver [alcance y objetivos](docs/project-overview.md).

| Componente | Estado verificable al 13 de diciembre de 2026 |
| --- | --- |
| Ingesta CAMMESA y Georef | Implementada; validada con archivos reales e idempotencia secuencial |
| Metadata y Staging | Implementados; registro SHA-256, auditoría y carga con PostgreSQL COPY para CAMMESA |
| Core | `core.provinces`, `core.province_aliases` y `core.hourly_demand` implementadas; 24 jurisdicciones, 22 equivalencias y 739.200 observaciones validadas |
| Comando de orquestación | Ejecuta Georef → CAMMESA → equivalencias → Core; no carga Analytics |
| Analytics | Esquema estrella creado por la migración 0008; población y conciliación Core–Analytics aún no disponibles en esta revisión |
| Dashboard | Nueve consultas SQL documentadas; no se verificó un dashboard construido en Metabase |
| AWS | Guía de despliegue y configuración local disponibles; despliegue público y acceso externo no verificados en el repositorio |

La [arquitectura](docs/architecture.md) distingue el modelo físico, el diseño objetivo y sus limitaciones. El modelo estrella y las consultas son parte del MVP aunque aún falten sus etapas operativas.

## Flujo implementado

`CAMMESA XLSX + Georef JSON → ingestas → Staging → equivalencias → Core`

`metadata` conserva fuentes, versiones y ejecuciones. El Extractor valida estructura, fechas, horas de 1 a 24, valores y totales; el Loader usa PostgreSQL COPY. Core selecciona la última versión exitosa de cada observación, conserva `staging_id` como linaje y evita escrituras innecesarias. El comando comprueba primero los archivos y la conexión, luego ejecuta cuatro etapas de procesamiento en orden. Se invoca manualmente; no hay scheduler.

En una validación histórica del 13 de diciembre de 2026 sobre una base temporal vacía con migraciones 0001–0008, la primera ejecución cargó 24 jurisdicciones Georef y 739.200 observaciones CAMMESA, creó o actualizó 22 equivalencias y afectó 739.200 observaciones Core en **32,22 s**. La segunda omitió ambas ingestas, no cambió equivalencias ni registros Core y terminó en **6,55 s**. Son tiempos locales, no garantías. La igualdad exacta de conteos y suma de demanda entre Staging y Core se comprobó para esa única versión exitosa; no debe extrapolarse a Staging con versiones superpuestas.

La última medición proporcionada registró **262 pruebas aprobadas**, **99,29 % de cobertura de `energia_ar`** (incluidas ramas) y Mypy sin errores en 38 archivos fuente. Son resultados históricos; las comprobaciones actuales se informan por separado.

## Tecnologías

Implementadas en el repositorio: Python 3.12, PostgreSQL 17.12, SQL, uv, openpyxl, Psycopg 3, Docker Compose, Metabase v0.64.11.2 como servicio opcional, Ruff, Mypy, Pytest y GitHub Actions. El acceso de solo lectura para Analytics se prepara mediante [un script SQL](scripts/create_readonly_user.sql). AWS EC2 está documentado como destino de despliegue, sin evidencia de una instancia activa en el repositorio. Airflow, S3, Power BI, dbt Core y FastAPI no forman parte del MVP implementado.

## Inicio rápido

Se requieren Git, uv y Docker con Compose V2. En PowerShell, desde un entorno nuevo:

```powershell
git clone https://github.com/CristianMansilla/energia-ar.git
cd energia-ar
uv sync --locked
Copy-Item .env.example .env
# Editar .env y reemplazar POSTGRES_PASSWORD=change_me.
docker compose up -d --wait
```

Aplicar las [migraciones en orden](docs/getting-started.md#aplicar-las-migraciones-sql), obtener los dos [archivos originales](docs/getting-started.md#obtener-los-archivos-de-datos) y ejecutar:

```powershell
uv run --locked python scripts/run_pipeline.py
```

`--georef-file`, `--cammesa-file` y `--help` están disponibles. El comando devuelve 0 al completar y 1 ante un error; imprime estados y métricas. Corre con uv en la máquina anfitriona, incluida la EC2; PostgreSQL corre en Docker. **Termina en Core:** no aplica migraciones, no llama a `scripts/create_readonly_user.sql` ni carga Analytics. Primero se aplican las migraciones; el usuario de solo lectura se crea manualmente después. La [guía de instalación](docs/getting-started.md) incluye comandos Bash, verificaciones SQL y pruebas.

Sin activar el perfil `metabase`, `docker compose up` inicia sólo PostgreSQL: las variables `METABASE_*` no se necesitan para ese uso, y `POSTGRES_READONLY_PASSWORD` se configura al ejecutar el script SQL. Metabase tiene una base PostgreSQL separada para su configuración. Las [consultas del dashboard](docs/dashboard-queries.sql) están preparadas para el esquema estrella, pero su existencia no acredita que el dashboard esté publicado. La [guía de despliegue](docs/deployment.md) describe los pasos previstos para EC2, los permisos, el acceso y los costos; no acredita un despliegue realizado.

## Documentación

| Documento | Tema principal |
| --- | --- |
| [Visión general](docs/project-overview.md) | Problema, MVP y requisitos académicos |
| [Arquitectura](docs/architecture.md) | Modelo relacional y dimensional, linaje, decisiones y estado |
| [Fuentes de datos](docs/data-sources.md) | Inventario CAMMESA y catálogo Georef |
| [Instalación](docs/getting-started.md) | Entorno, migraciones, comando y validación |
| [Guía de ingesta](docs/ingestion-guide.md) | Desarrollo de pipelines y transformaciones |
| [Consultas del dashboard](docs/dashboard-queries.sql) | Nueve preguntas SQL para Metabase |
| [Despliegue](docs/deployment.md) | Procedimiento previsto para AWS y seguridad |
| [Contribuir](CONTRIBUTING.md) y [flujo de desarrollo](docs/development-workflow.md) | Colaboración, Git y calidad |
| [Perfilado CAMMESA](docs/data-profiling/hourly-demand-by-province.md) | Resultados y reglas del archivo original |

## Equipo

| Persona | Asignación original del MVP | Contribución integrada verificable | Pendiente o sin evidencia en Git |
| --- | --- | --- | --- |
| Cristian Mansilla | Liderazgo y coordinación técnica; Georef, Core y comando único | Base técnica e ingesta CAMMESA; Georef, equivalencias, Core y orquestación | Integración de la futura carga de Analytics al flujo completo |
| Agustina Aylen Solis | Esquema estrella, carga y validación Core–Analytics; dashboard | Migración 0008 con la estructura del esquema estrella | Scripts de carga y conciliación; dashboard construido y filtros |
| Ana Fiorella Arduino de Michielis | Metabase, usuario de solo lectura, AWS y acceso docente | Compose y `.env.example` de Metabase, script del usuario, guía de despliegue, consultas SQL y README del PR integrado | Instancia EC2, ejecución del despliegue, permisos efectivos y acceso docente por verificar fuera de Git |
| Milo Tahiel Rodriguez Antorena | Equivalencias de nombres, consultas SQL, README, informe, video y Crew Control | No hay commits atribuibles a Milo en el historial integrado revisado | Su aporte a las equivalencias y las tareas externas requieren confirmación; los commits de consultas y README figuran a nombre de Fiorella |

La planificación también asignó revisiones cruzadas. Un merge en Git no demuestra por sí solo quién revisó cada PR; las revisiones y los checkpoints de Crew Control requieren verificación aparte.

## Seguridad y límites

Las credenciales, `.env`, claves privadas y archivos originales quedan fuera de Git. Antes de aprovisionar AWS se verifican elegibilidad y costos de la cuenta y se configura Zero-Spend Budget con alertas de gasto real y, cuando estén disponibles, proyectado. Un presupuesto **no bloquea automáticamente los cargos**. El despliegue previsto usa HTTP para Metabase: restringir SSH y la base de datos no cifra el tráfico del navegador. El enlace y las credenciales de evaluación se comunican por canales privados.

El requisito académico de dos relaciones N:N físicas merece revisión: `core.province_aliases` relaciona fuentes y jurisdicciones, pero no existe `core.calendar_days` ni una segunda relación física provincia–día con ambas claves foráneas. La [arquitectura](docs/architecture.md#requisitos-académicos-y-límites-del-modelo) explica la diferencia y las opciones de resolución.
