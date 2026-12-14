# EnergiaAR

**Plataforma de ingeniería de datos para la demanda eléctrica argentina** · Proyecto final del Bootcamp 5.0 Data & Cloud de Devlights · MVP con despliegue AWS verificado el 14 de diciembre de 2026.

EnergiaAR transforma la demanda horaria por provincia de CAMMESA en datos trazables para análisis. Integra Georef, normaliza observaciones en PostgreSQL y dispone de modelos Analytics para demanda horaria y Balance Mensual. El despliegue AWS, el acceso HTTPS y el dashboard de demanda horaria están verificados. La [validación funcional](docs/validation/aws-deployment-validation.md#validación-funcional-del-dashboard) registra hallazgos aún pendientes de corrección.

## Alcance y estado

El MVP utiliza **un dataset energético principal**: 33.600 filas horarias × 22 series provinciales = 739.200 observaciones, del 2023-01-01 al 2026-10-31. CAMMESA es la fuente energética; Georef aporta 24 jurisdicciones oficiales y 22 equivalencias. Las jurisdicciones sin observaciones no se interpretan como demanda cero. Balance Mensual es una ampliación validada, independiente del comando principal; los demás Excel, el clima y las cargas programadas quedan fuera de la entrega mínima. Ver [alcance y objetivos](docs/project-overview.md).

| Componente | Estado verificado al 14 de diciembre de 2026 |
| --- | --- |
| Ingesta CAMMESA y Georef | Implementada; validada con archivos reales e idempotencia secuencial |
| Metadata y Staging | Implementados; registro SHA-256, auditoría y carga con PostgreSQL COPY para CAMMESA |
| Core | `core.provinces`, `core.province_aliases` y `core.hourly_demand` implementadas; 24 jurisdicciones, 22 equivalencias y 739.200 observaciones validadas |
| Comando de orquestación | Ejecuta Georef → CAMMESA → equivalencias → Core; no carga Analytics |
| Analytics | Carga y conciliación horaria publicadas; Balance Mensual hasta Analytics validado por separado; migraciones 0008–0010 |
| Metabase | Dashboard horario de cuatro pestañas y nueve visualizaciones publicado en AWS; acceso de Profesores verificado, con hallazgos funcionales y de presentación pendientes |
| AWS | EC2 en us-east-1 con Ubuntu, Caddy HTTPS, tres servicios healthy y acceso de evaluación verificado |

Acceder desde el navegador al [sitio de EnergiaAR](https://energia-ar.duckdns.org) o al [dashboard Demanda eléctrica por provincia](https://energia-ar.duckdns.org/dashboard/2-demanda-electrica-por-provincia). Se requiere autenticación; las credenciales se entregan por un canal privado. Durante el período de evaluación no hace falta VPN, SSH ni instalar software. El entorno podrá detenerse después para controlar costos.

La [arquitectura](docs/architecture.md) distingue los dos modelos estrella y sus límites. El [smoke test local](docs/validation/infrastructure-smoke-test.md) y la [validación AWS](docs/validation/aws-deployment-validation.md) registran evidencias de entornos distintos.

## Flujo implementado

`CAMMESA XLSX + Georef JSON → ingestas → Staging → equivalencias → Core`

`metadata` conserva fuentes, versiones y ejecuciones. El Extractor valida estructura, fechas, horas de 1 a 24, valores y totales; el Loader usa PostgreSQL COPY. Core selecciona la última versión exitosa de cada observación, conserva `staging_id` como linaje y evita escrituras innecesarias. El comando comprueba primero los archivos y la conexión, luego ejecuta cuatro etapas de procesamiento en orden. Se invoca manualmente; no hay scheduler.

En una validación histórica del 13 de diciembre de 2026 sobre una base temporal vacía con migraciones 0001–0008, la primera ejecución cargó 24 jurisdicciones Georef y 739.200 observaciones CAMMESA, creó o actualizó 22 equivalencias y afectó 739.200 observaciones Core en **32,22 s**. La segunda omitió ambas ingestas, no cambió equivalencias ni registros Core y terminó en **6,55 s**. Son tiempos locales, no garantías. La igualdad exacta de conteos y suma de demanda entre Staging y Core se comprobó para esa única versión exitosa; no debe extrapolarse a Staging con versiones superpuestas.

La validación local anterior a esta actualización documental registró **285 pruebas aprobadas**, ninguna omitida, **95,81 % de cobertura de `energia_ar`** (incluidas ramas) y Ruff, formato y Mypy aprobados. [CI](docs/technical-debt.md) aún omite las pruebas mensuales de integración por falta de una base `*_test` dedicada. Estas cifras no proceden de una ejecución nueva para editar documentos.

## Tecnologías

Implementadas en el repositorio: Python 3.12, PostgreSQL 17.12, SQL, uv, openpyxl, Psycopg 3, Docker Compose, Metabase v0.64.11.2 como servicio opcional, Ruff, Mypy, Pytest y GitHub Actions. El acceso de solo lectura para Analytics se prepara mediante [un script SQL](scripts/create_readonly_user.sql). AWS EC2 alojó el despliegue verificado el 14/12/2026; [Caddy](docs/deployment.md) proporciona HTTPS. Airflow, S3, Power BI, dbt Core y FastAPI no forman parte del MVP implementado.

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

Sin activar el perfil `metabase`, `docker compose up` inicia sólo PostgreSQL. Metabase tiene una base PostgreSQL separada para su configuración. La carga Analytics horaria y los comandos mensuales se ejecutan aparte del comando principal; la [guía de despliegue](docs/deployment.md) indica el orden y las verificaciones. Las [consultas horarias](docs/dashboard-queries.sql) sustentan el dashboard publicado, sujeto a los [hallazgos de validación](docs/validation/aws-deployment-validation.md#hallazgos-pendientes-de-corrección). Las [consultas mensuales](docs/monthly-balance-dashboard-queries.sql) corresponden al dataset independiente de Balance Mensual; no se ha verificado un dashboard mensual.

## Documentación

| Documento | Tema principal |
| --- | --- |
| [Visión general](docs/project-overview.md) | Problema, objetivos y alcance del MVP |
| [Arquitectura](docs/architecture.md) | Modelo relacional y dimensional, linaje, decisiones y estado |
| [Fuentes de datos](docs/data-sources.md) | Inventario CAMMESA y catálogo Georef |
| [Instalación](docs/getting-started.md) | Entorno, migraciones, comando y validación |
| [Guía de ingesta](docs/ingestion-guide.md) | Desarrollo de pipelines y transformaciones |
| [Consultas del dashboard](docs/dashboard-queries.sql) | Nueve preguntas SQL para Metabase |
| [Despliegue](docs/deployment.md) | Arquitectura y secuencia ejecutada en EC2 |
| [Operación](docs/operations.md) | Diagnóstico, respaldos y mantenimiento recomendados |
| [Validación AWS](docs/validation/aws-deployment-validation.md) | Resultados observados y pendientes |
| [Validación local](docs/validation/infrastructure-smoke-test.md) | Evidencia funcional del smoke test aislado |
| [Deuda técnica](docs/technical-debt.md) | Límites comprobados y decisiones futuras |
| [Balance Mensual](docs/monthly-balance-pipeline.md) | Flujo mensual independiente hasta Analytics |
| [Contribuir](CONTRIBUTING.md) y [flujo de desarrollo](docs/development-workflow.md) | Colaboración, Git y calidad |
| [Perfilado CAMMESA](docs/data-profiling/hourly-demand-by-province.md) | Resultados y reglas del archivo original |

## Equipo

| Nombre | Función |
| --- | --- |
| Cristian Mansilla | Líder y coordinador técnico |
| Agustina Aylen Solis | Ingeniería de datos: Analytics y dashboard |
| Ana Fiorella Arduino de Michielis | Ingeniería de datos: Metabase y despliegue AWS |
| Milo Tahiel Rodriguez Antorena | Datos de apoyo, documentación y entrega |

## Seguridad y límites

Las credenciales, `.env`, claves privadas y archivos originales quedan fuera de Git. Revisar Billing, créditos y costos efectivos: no está demostrado que la infraestructura sea gratuita. AWS Budgets alerta, pero **no bloquea automáticamente los cargos**. Metabase se publica mediante Caddy y HTTPS; el túnel SSH es una alternativa administrativa. Las credenciales de evaluación se comunican por canales privados.
