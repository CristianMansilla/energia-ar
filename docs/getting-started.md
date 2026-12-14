# EnergiaAR — Instalación y validación local

Esta guía configura una computadora nueva para ejecutar el flujo **hasta Core**. No requiere AWS. Para el servidor existente y sus resultados, consultar [despliegue](deployment.md) y [validación AWS](validation/aws-deployment-validation.md). No se ejecutó una instalación local desde cero durante esta actualización documental.

## Requisitos

Git, [uv](https://docs.astral.sh/uv/), Python 3.12 y Docker con Compose V2. PostgreSQL corre en Docker; no se instala directamente ni se usan instalaciones `pip` separadas para este proyecto. Los archivos originales de CAMMESA y Georef no están en Git. En Windows, instalar [Git](https://git-scm.com/downloads), uv (`winget install --id astral-sh.uv -e`) y [Docker Desktop](https://www.docker.com/products/docker-desktop/); iniciar Docker Desktop antes de continuar. En otros sistemas, seguir las instrucciones oficiales de esas herramientas.

Verificar `git --version`, `uv --version`, `docker compose version` y `docker info` en la terminal. `docker info` debe conectar con el motor. Quien use VS Code puede seleccionar el intérprete `.venv/Scripts/python.exe` en Windows o `.venv/bin/python` en Linux/macOS después de `uv sync --locked`; el editor es opcional.

## Clonar y configurar

**PowerShell:**

```powershell
git clone https://github.com/CristianMansilla/energia-ar.git
Set-Location energia-ar
uv python install 3.12
uv sync --locked
Copy-Item .env.example .env
```

**Bash:**

```bash
git clone https://github.com/CristianMansilla/energia-ar.git
cd energia-ar
uv python install 3.12
uv sync --locked
cp .env.example .env
```

Editar `.env` antes de iniciar servicios y reemplazar `POSTGRES_PASSWORD=change_me`. No sobrescribir un `.env` existente ni publicarlo. `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB` y `POSTGRES_USER` configuran la conexión. Las variables `METABASE_*` sólo se necesitan al activar Metabase; `POSTGRES_READONLY_PASSWORD`, al ejecutar `scripts/create_readonly_user.sql`. Editar `.env` después de crear un volumen PostgreSQL no cambia las credenciales ya almacenadas.

Comprobar que el archivo de secretos no se versiona con `git check-ignore .env`. Tras instalar dependencias, `uv run --locked python --version` debe indicar Python 3.12 y `uv run --locked python -c "import energia_ar; print('EnergiaAR OK')"` debe poder importar el paquete.

## Iniciar PostgreSQL

```powershell
docker compose up -d --wait postgres
docker compose ps
```

Los mismos comandos funcionan en Bash. Compose utiliza PostgreSQL 17.12 y publica 5432 sólo en `127.0.0.1`. Si el puerto está ocupado, cambiar `POSTGRES_PORT` antes de iniciar. No ejecutar `docker compose down -v` como diagnóstico: borra los datos locales.

Verificar la conexión con `docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "SELECT current_database(), current_user;"` (adaptar usuario y base si cambiaron). Para diagnosticar el servicio, usar `docker compose logs postgres`.

## Aplicar las migraciones SQL

Las migraciones 0001–0010 crean Metadata, Staging, Core y las dos estructuras Analytics. `scripts/run_pipeline.py` **no** las aplica. En una base nueva se ejecutan en orden, con una transacción independiente por archivo y detención ante el primer error. En una base existente se aplican únicamente las migraciones pendientes.

**PowerShell** (adaptar usuario y base si se cambiaron en `.env`):

```powershell
$migrations = Get-ChildItem migrations -Filter *.sql | Sort-Object Name
foreach ($migration in $migrations) {
    Get-Content -Raw -LiteralPath $migration.FullName | docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar --set=ON_ERROR_STOP=1 --single-transaction --file=-
    if ($LASTEXITCODE -ne 0) { throw "Migration failed: $($migration.Name)" }
}
```

**Bash:**

```bash
for migration in migrations/*.sql; do
  docker compose exec -T postgres sh -c 'psql -v ON_ERROR_STOP=1 --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f -' < "$migration" || exit 1
done
```

`-f -` es necesario para que `--single-transaction` envuelva el contenido recibido por entrada estándar. Un fallo revierte sólo la migración actual; las anteriores permanecen aplicadas. En una base persistente, identificar y aplicar **sólo las pendientes**: no hay registro automático de versiones ni checksums.

Comprobar las estructuras con `docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "\dn"` y `-c "\dt metadata.*"`, `-c "\dt staging.*"`, `-c "\dt core.*"`, `-c "\dt analytics.*"`. Con 0001–0010, una base nueva contiene 17 tablas distribuidas en los cuatro schemas.

## Obtener los archivos de datos

El [catálogo de fuentes](data-sources.md) documenta origen y cobertura. Obtener la versión acordada por el equipo y conservarla sin edición en:

```text
data/bronze/cammesa/excel/Demanda Horaria por Provincia.xlsx
data/bronze/georef/json/provincias.json
data/bronze/cammesa/excel/Balance Mensual.xlsx
```

El tercer archivo sólo se necesita para ejecutar la ampliación mensual.

Crear los directorios con `New-Item -ItemType Directory -Force` o `mkdir -p` si faltan. Verificar SHA-256 con `Get-FileHash <ruta> -Algorithm SHA256` o `sha256sum <ruta>` al compartir archivos. Los originales quedan fuera de Git.

## Ejecutar el pipeline hasta Core

```powershell
uv run --locked python scripts/run_pipeline.py
```

El mismo comando funciona en Bash y corre con uv en el host, no dentro de Docker. `--help` muestra `--georef-file` y `--cammesa-file` para reemplazar rutas predeterminadas. El script comprueba ambos archivos y PostgreSQL, luego ejecuta Georef, CAMMESA, equivalencias y Core. Imprime estados y métricas; devuelve 0 al completar y 1 ante un error. La ejecución es manual: **no** aplica migraciones ni llama a `scripts/create_readonly_user.sql`; tampoco carga Analytics, configura Metabase o programa ejecuciones periódicas. El usuario de solo lectura se crea por separado después de las migraciones, cuando se vaya a conectar Metabase.

La validación histórica del 13 de diciembre en una base temporal vacía obtuvo 24 jurisdicciones, 22 equivalencias y 739.200 observaciones Core. Una segunda ejecución registró `SKIPPED` para ambas fuentes y 0 escrituras Core. Los tiempos locales fueron 32,22 s y 6,55 s, sin garantía para otros entornos.

## Verificar datos y calidad

Con los archivos de referencia y una sola versión exitosa:

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "SELECT count(*) FROM core.provinces;"
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "SELECT count(*) FROM core.province_aliases;"
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "SELECT count(*), min(reporting_date), max(reporting_date), count(DISTINCT reporting_date) FROM core.hourly_demand;"
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "SELECT status, pipeline_name, rows_loaded FROM metadata.ingestion_runs ORDER BY run_id DESC LIMIT 10;"
```

Los resultados históricos fueron 24, 22, 739.200 y 1.400 fechas de 2023-01-01 a 2026-10-31. La igualdad de **todo** Staging con Core se comprobó sólo con una única versión exitosa; Core consolida versiones superpuestas. Analytics puede estar vacío aunque sus tablas existan.

Para revisar trazabilidad e idempotencia, consultar `metadata.source_files` (fuente, nombre y SHA-256) y `metadata.ingestion_runs` (estado y contadores). Repetir el comando con los mismos archivos debe registrar `SKIPPED` para ambas ingestas y no aumentar `staging.hourly_demand`; Core no debería reescribir observaciones idénticas. Hacer esa comprobación sólo en una base de desarrollo o temporal.

La carga y conciliación de Analytics horario, Balance Mensual y el rol readonly se ejecutan **por separado**. La [guía de despliegue](deployment.md#orden-de-puesta-en-marcha-en-una-base-nueva) ofrece los comandos Bash completos en orden; la [guía mensual](monthly-balance-pipeline.md) explica su contrato. El [smoke test](validation/infrastructure-smoke-test.md) registra una ejecución local aislada de ese recorrido.

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest -m unit
uv run --locked pytest --cov=energia_ar --cov-report=term-missing
```

La suite completa incluye pruebas de integración con PostgreSQL; `uv run --locked pytest -m integration` las ejecuta por separado. Ejecutarla sólo en un entorno aislado y con migraciones aplicadas: algunas pruebas alteran datos. La validación de código anterior a esta actualización documental obtuvo 285 pruebas aprobadas y 95,81 % de cobertura. Las pruebas mensuales de integración exigen `MONTHLY_BALANCE_TEST_DATABASE` igual a `POSTGRES_DB` y un nombre `*_test`; sin ello se omiten, como ocurre en el [CI actual](technical-debt.md).

## Metabase opcional

Para explorarlo localmente, configurar `METABASE_DB_PASSWORD`, una clave persistente `METABASE_ENCRYPTION_SECRET_KEY`, `POSTGRES_READONLY_PASSWORD` y `COMPOSE_PROFILES=metabase` en `.env`; después ejecutar `docker compose up -d --wait`. Por defecto escucha en `http://localhost:4000` y guarda su configuración en un PostgreSQL separado. El [script de acceso](../scripts/create_readonly_user.sql) prepara el rol de sólo lectura tras las migraciones. La [guía de despliegue](deployment.md) detalla permisos y verificación.

Las [nueve consultas SQL](dashboard-queries.sql) dependen de poblar Analytics. Las tablas creadas por 0008 no prueban que existan datos, tarjetas o filtros en Metabase.

## Problemas frecuentes

| Síntoma | Comprobación |
| --- | --- |
| `uv` o Python no se reconocen | Revisar la instalación y reiniciar la terminal. |
| Docker no responde | Iniciar Docker Desktop o el daemon y consultar `docker compose ps`. |
| Puerto 5432 ocupado | Revisar `POSTGRES_PORT` y el proceso que ocupa el puerto. |
| Error de autenticación | Comparar `.env` con el volumen ya creado; editar `.env` no cambia ese volumen. |
| Falta una tabla | Aplicar sólo las migraciones pendientes, en orden. |
| Falta un archivo | Comprobar la ruta o pasar las opciones `--georef-file` y `--cammesa-file`. |
| `FAILED` | Leer `metadata.ingestion_runs.error_message` y corregir la causa sin modificar el original. |
| `SKIPPED` | La misma versión y pipeline ya tienen una ejecución exitosa. |
| Fallan pruebas de integración | Verificar base aislada, conexión y migraciones. |
