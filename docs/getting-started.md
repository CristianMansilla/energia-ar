# EnergiaAR — Instalación y configuración

Esta guía permite configurar el entorno local y ejecutar el pipeline de referencia. Requiere el archivo original de CAMMESA para la ingesta con datos reales; las pruebas automatizadas emplean sus propios datos de prueba.

## Requisitos previos

Antes de comenzar, se recomienda disponer de las siguientes
herramientas:

| Herramienta | Versión o requisito | Propósito |
| --- | --- | --- |
| Git | Versión estable | Control de versiones |
| GitHub | Cuenta activa | Colaboración |
| Python | 3.12.x | Lenguaje de desarrollo |
| uv | Versión compatible con uv.lock | Gestión de Python y dependencias |
| Docker | Versión estable | Contenedores |
| Docker Compose | V2 | Infraestructura local |
| Visual Studio Code | Recomendado | Editor de código |
| PostgreSQL | 17.12 mediante Docker | Base de datos |

No es necesario instalar PostgreSQL directamente en el sistema
operativo, ya que el proyecto utiliza Docker Compose.

Tampoco es necesario instalar manualmente las dependencias de
Python mediante pip.

uv administra el entorno virtual y las dependencias del proyecto.

## Instalación de herramientas

### Git

Descargar e instalar Git desde:

https://git-scm.com/downloads

Verificar la instalación:

```powershell
git --version
```

Configurar el nombre y correo electrónico del desarrollador:

```powershell
git config --global user.name "Nombre Apellido"
git config --global user.email "correo@example.com"
```

Se recomienda utilizar el correo asociado a la cuenta de GitHub
o el correo privado proporcionado por GitHub.

Verificar la configuración:

```powershell
git config --global user.name
git config --global user.email
```

### Visual Studio Code

Descargar e instalar Visual Studio Code desde:

https://code.visualstudio.com/

Extensiones recomendadas:

- Python.
- Pylance.
- Ruff.
- Docker o Container Tools.
- GitLens.
- Markdown All in One.

Las extensiones son herramientas auxiliares y no constituyen
dependencias obligatorias del proyecto.

### uv

uv es la herramienta utilizada para administrar versiones de Python,
entornos virtuales y dependencias.

Documentación oficial:

https://docs.astral.sh/uv/

En Windows, puede instalarse mediante WinGet:

```powershell
winget install --id astral-sh.uv -e
```

Cerrar y volver a abrir la terminal después de la instalación.

Verificar:

```powershell
uv --version
```

### Python

EnergiaAR requiere una versión de Python 3.12.

El archivo .python-version establece la versión utilizada
por el proyecto.

Una vez clonado el repositorio, ejecutar:

```powershell
uv python install
```

uv utilizará la versión solicitada por la configuración
del proyecto.

No es necesario configurar manualmente un entorno virtual.

### Docker Desktop

Descargar e instalar Docker Desktop desde:

https://www.docker.com/products/docker-desktop/

En Windows se recomienda utilizar el backend basado en WSL 2.

Cuando corresponda, habilitar la virtualización y los componentes
requeridos por Docker Desktop.

Iniciar Docker Desktop y verificar:

```powershell
docker --version
docker compose version
docker info
```

El comando docker info deberá mostrar información del motor
de Docker sin errores de conexión.

Docker Desktop debe permanecer iniciado mientras se utilice
la base de datos local.

## Clonar el repositorio

Seleccionar un directorio de trabajo.

Ejemplo en Windows:

```powershell
New-Item -ItemType Directory -Path C:\Devlights -Force
Set-Location C:\Devlights
```

Clonar el repositorio:

```powershell
git clone https://github.com/CristianMansilla/energia-ar.git
```

Ingresar al directorio:

```powershell
Set-Location energia-ar
```

Abrir el proyecto en Visual Studio Code:

```powershell
code .
```

La ubicación C:\Devlights es únicamente una recomendación.

Cada integrante puede utilizar su propio directorio de trabajo.

Todos los comandos posteriores deberán ejecutarse desde la raíz
del repositorio, salvo que se indique lo contrario.

Verificar el estado inicial:

```powershell
git branch --show-current
git status
```

La rama inicial deberá ser main y no deberán existir cambios
locales pendientes.

## Instalar las dependencias

El proyecto administra las dependencias mediante:

- pyproject.toml
- uv.lock
- uv

El archivo pyproject.toml contiene la configuración general,
dependencias y herramientas de desarrollo.

El archivo uv.lock registra las versiones resueltas de las
dependencias para facilitar instalaciones reproducibles.

Ejecutar:

```powershell
uv sync --locked
```

Este comando:

- Obtiene la versión de Python requerida, si resulta necesario.
- Crea el entorno virtual local.
- Instala el proyecto.
- Instala las dependencias.
- Instala las herramientas de desarrollo.
- Respeta las versiones registradas en uv.lock.

Verificar la versión de Python utilizada:

```powershell
uv run --locked python --version
```

Verificar que el proyecto puede importarse correctamente:

```powershell
uv run --locked python -c "import energia_ar; print('EnergiaAR OK')"
```

También puede ejecutarse el punto de entrada del proyecto:

```powershell
uv run --locked energia-ar
```

Este punto de entrada no ejecuta automáticamente todos los
pipelines ni inicia un dashboard.

Su comportamiento depende de la implementación actual del proyecto.

### Configurar el intérprete en VS Code

Abrir la paleta de comandos mediante:

Ctrl + Shift + P

Seleccionar:

Python: Select Interpreter

Elegir el intérprete correspondiente al entorno virtual
del proyecto.

En Windows, normalmente se encontrará en:

```text
.venv\Scripts\python.exe
```

Esto permite que Visual Studio Code utilice las dependencias
instaladas por uv.

### Consideraciones sobre dependencias

No se deberá modificar uv.lock manualmente.

Tampoco se recomienda ejecutar instalaciones independientes
mediante pip sobre el entorno del proyecto.

Cuando sea necesario agregar una dependencia, deberá utilizarse
uv y justificarse su incorporación en el Pull Request.

## Configuración de variables de entorno

EnergiaAR utiliza variables de entorno para configurar
la conexión con PostgreSQL.

El repositorio proporciona el archivo:

```text
.env.example
```

Este archivo funciona como plantilla y no contiene credenciales
reales de un entorno productivo.

Crear una copia local:

```powershell
Copy-Item .env.example .env
```

Este comando debe ejecutarse durante la configuración inicial.

Si ya existe un archivo .env, no deberá sobrescribirse sin
verificar previamente su contenido.

Abrir el archivo:

```powershell
code .env
```

Configuración inicial de referencia:

```dotenv
POSTGRES_HOST=127.0.0.1
POSTGRES_DB=energia_ar
POSTGRES_USER=energia_ar_admin
POSTGRES_PASSWORD=change_me
POSTGRES_PORT=5432
```

Reemplazar change_me por una contraseña local segura.

### Variables disponibles

| Variable | Descripción |
| --- | --- |
| POSTGRES_HOST | Dirección del servidor PostgreSQL |
| POSTGRES_DB | Nombre de la base de datos |
| POSTGRES_USER | Usuario de PostgreSQL |
| POSTGRES_PASSWORD | Contraseña del usuario |
| POSTGRES_PORT | Puerto de conexión local |

Cada integrante puede utilizar sus propias credenciales locales.

Se recomienda conservar el nombre de la base de datos y el
usuario predeterminados para facilitar el seguimiento
de esta documentación.

### Consideraciones de seguridad

- No publicar el archivo .env.
- No incluir contraseñas reales en el código fuente.
- No compartir credenciales mediante commits.
- No utilizar credenciales productivas en el entorno local.
- No modificar .env.example con información personal.

El archivo .env debe permanecer excluido del control de versiones.

Verificar:

```powershell
git check-ignore .env
```

El resultado esperado es:

```text
.env
```

## Iniciar PostgreSQL

EnergiaAR utiliza Docker Compose para administrar
una instancia local de PostgreSQL 17.12.

La configuración se encuentra en:

[compose.yaml](../compose.yaml)

Iniciar los servicios:

```powershell
docker compose up -d --wait
```

Este comando:

- Descarga la imagen de PostgreSQL si no está disponible.
- Crea los recursos necesarios.
- Crea el volumen persistente.
- Inicia el contenedor.
- Espera a que el servicio se encuentre disponible.

Verificar el estado:

```powershell
docker compose ps
```

El servicio postgres deberá encontrarse iniciado y saludable.

Si se necesita revisar los registros del contenedor:

```powershell
docker compose logs postgres
```

Para visualizar los registros en tiempo real:

```powershell
docker compose logs -f postgres
```

Utilizar Ctrl + C para salir de la visualización de logs.

Esto no detiene el contenedor.

## Verificar la conexión a PostgreSQL

Conectar utilizando el cliente psql incluido en el contenedor:

```powershell
docker compose exec postgres psql -U energia_ar_admin -d energia_ar
```

Una vez dentro de PostgreSQL, ejecutar:

```sql
SELECT version();
```

Verificar la conexión:

```sql
SELECT 1;
```

Consultar la base de datos actual:

```sql
SELECT current_database();
```

Consultar el usuario actual:

```sql
SELECT current_user;
```

Salir de psql:

```text
\q
```

También pueden ejecutarse consultas directamente desde PowerShell:

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "SELECT 1;"
```

Si se modificaron POSTGRES_USER o POSTGRES_DB, deberán
adaptarse los comandos correspondientes.

## Aplicar las migraciones SQL

Las estructuras de la base de datos se administran mediante
archivos SQL versionados.

Directorio:

[migrations/](../migrations/)

Las migraciones establecen los schemas, tablas, restricciones
y registros iniciales necesarios para el funcionamiento
del proyecto.

### Migraciones iniciales

Al 11 de diciembre de 2026, el proyecto dispone de:

| Migración | Propósito |
| --- | --- |
| 0001_create_schemas.sql | Creación de schemas |
| 0002_create_ingestion_metadata.sql | Tablas de metadata |
| 0003_seed_data_sources.sql | Registro inicial de proveedores |
| 0004_create_provinces.sql | Catálogo provincial |
| 0005_create_staging_hourly_demand.sql | Staging de demanda horaria |

Esta lista podrá ampliarse a medida que evolucione el proyecto.

Consultar las migraciones disponibles:

```powershell
Get-ChildItem migrations -Filter *.sql |
    Sort-Object Name |
    Select-Object Name
```

### Ejecutar las migraciones desde PowerShell

El siguiente procedimiento está destinado a una base
de datos nueva que todavía no recibió las migraciones.

Ejecutar el bloque completo:

```powershell
$migrations = Get-ChildItem migrations -Filter *.sql |
    Sort-Object Name

foreach ($migration in $migrations) {
    Write-Host "Applying $($migration.Name)"

    Get-Content -Raw -LiteralPath $migration.FullName |
        docker compose exec -T postgres psql `
            -U energia_ar_admin `
            -d energia_ar `
            --set=ON_ERROR_STOP=1 `
            --single-transaction

    if ($LASTEXITCODE -ne 0) {
        throw "Migration failed: $($migration.Name)"
    }
}

Write-Host "All migrations completed successfully."
```

El procedimiento:

1. Identifica los archivos SQL.
2. Los ordena por nombre.
3. Ejecuta cada migración.
4. Utiliza una transacción independiente por migración.
5. Interrumpe el proceso si se detecta un error.

ON_ERROR_STOP evita continuar la ejecución de una migración
cuando PostgreSQL informa un error.

La opción single-transaction permite revertir las operaciones
de la migración actual si esta falla.

Las migraciones anteriores ejecutadas correctamente permanecen
aplicadas.

### Consideraciones importantes

Actualmente el proyecto no dispone de un gestor automático
que registre las versiones de migraciones aplicadas.

Por este motivo:

- No ejecutar indiscriminadamente todas las migraciones
  sobre una base de datos existente.
- Identificar cuáles ya fueron aplicadas.
- Aplicar únicamente las migraciones pendientes.
- No modificar migraciones previamente integradas a main
  sin coordinación.
- No eliminar datos existentes para resolver errores
  de migración sin analizar previamente su causa.

Cuando se incorporen mecanismos automáticos de administración
de migraciones, esta guía deberá actualizarse.

### Verificar las estructuras creadas

Consultar los schemas:

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "\dn"
```

Consultar las tablas de metadata:

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "\dt metadata.*"
```

Consultar las tablas de staging:

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "\dt staging.*"
```

Consultar las tablas de core:

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "\dt core.*"
```

Entre las estructuras disponibles deberán encontrarse:

- metadata.data_sources
- metadata.source_files
- metadata.ingestion_runs
- staging.hourly_demand
- core.provinces

Consultar los proveedores registrados:

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "SELECT * FROM metadata.data_sources;"
```

El proveedor CAMMESA deberá encontrarse registrado.

## Verificaciones de calidad

Desde la raíz del repositorio:

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
```

Las reglas y el uso durante el desarrollo se documentan en [Flujo de desarrollo](development-workflow.md#controles-de-calidad).

## Ejecutar las pruebas automatizadas

EnergiaAR utiliza Pytest para ejecutar pruebas unitarias
y de integración.

La configuración se encuentra en:

[pyproject.toml](../pyproject.toml)

### Pruebas unitarias

```powershell
uv run --locked pytest -m unit
```

Las pruebas unitarias validan comportamientos de componentes
individuales.

Normalmente no requieren una conexión activa a PostgreSQL.

### Pruebas de integración

Antes de ejecutar estas pruebas, verificar que PostgreSQL
se encuentre disponible y que las migraciones estén aplicadas.

```powershell
docker compose ps
```

Ejecutar:

```powershell
uv run --locked pytest -m integration
```

Estas pruebas verifican la interacción con componentes reales,
incluyendo PostgreSQL.

No deberán ejecutarse contra bases de datos productivas
ni contra entornos compartidos que contengan información
que deba preservarse.

### Suite completa de pruebas

```powershell
uv run --locked pytest
```

### Suite completa con cobertura

```powershell
uv run --locked pytest --cov=energia_ar --cov-report=term-missing
```

Este comando ejecuta las pruebas y genera un reporte
de cobertura del código Python.

El [README](../README.md#tecnologías-y-calidad) informa la medición de referencia. La cantidad de pruebas y la cobertura pueden cambiar; utilizar el resultado de esta ejecución para validar el entorno actual.

### Validación completa antes de publicar cambios

Ejecutar:

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest --cov=energia_ar --cov-report=term-missing
```

Todos los controles deberán finalizar satisfactoriamente
antes de presentar un Pull Request.

## Obtener los archivos de datos

Los archivos originales utilizados por EnergiaAR corresponden
a datos públicos de CAMMESA y a información geográfica
complementaria de Georef.

Actualmente se almacenan localmente dentro de la capa Bronze.

Estructura de referencia:

```text
data/
└── bronze/
    ├── cammesa/
    │   └── excel/
    │       └── Demanda Horaria por Provincia.xlsx
    └── georef/
        └── json/
            └── provincias.json
```

Los archivos originales no forman parte de las dependencias
instaladas mediante uv.

Tampoco se deberá asumir que se descargan automáticamente
al clonar el repositorio.

Cada integrante deberá obtener los archivos correspondientes
a su tarea mediante:

- Descarga desde la fuente original.
- Distribución coordinada por el equipo.
- Almacenamiento centralizado, cuando se implemente.

Consultar la [documentación de fuentes de datos](data-sources.md).

### Crear los directorios locales

Si los directorios todavía no existen, ejecutar:

```powershell
New-Item -ItemType Directory `
    -Path data/bronze/cammesa/excel -Force

New-Item -ItemType Directory `
    -Path data/bronze/georef/json -Force
```

### Archivo de demanda horaria

Colocar el archivo original en:

```text
data/bronze/cammesa/excel/Demanda Horaria por Provincia.xlsx
```

Verificar su existencia:

```powershell
Test-Path "data/bronze/cammesa/excel/Demanda Horaria por Provincia.xlsx"
```

Resultado esperado:

```text
True
```

Consultar su información:

```powershell
Get-Item "data/bronze/cammesa/excel/Demanda Horaria por Provincia.xlsx" |
    Select-Object Name, Length, LastWriteTime
```

### Verificar el hash del archivo

```powershell
Get-FileHash `
    "data/bronze/cammesa/excel/Demanda Horaria por Provincia.xlsx" `
    -Algorithm SHA256
```

El hash permite identificar el contenido del archivo.

Dos integrantes que utilicen exactamente el mismo archivo
deberán obtener el mismo hash SHA-256.

Si el contenido cambia, se obtendrá un hash diferente.

No se deberán realizar modificaciones manuales sobre
los archivos originales.

### Catálogo geográfico

El catálogo de Georef puede obtenerse mediante:

https://apis.datos.gob.ar/georef/api/provincias?campos=id,nombre&max=24&orden=id

Ubicación de referencia:

```text
data/bronze/georef/json/provincias.json
```

Actualmente se dispone de una copia local del catálogo.

La integración automatizada con PostgreSQL se encuentra
pendiente.

Si el servicio no está disponible, se deberá utilizar
una copia previamente validada y coordinada por el equipo.

## Ejecutar el pipeline de referencia

El pipeline de demanda horaria constituye la primera
implementación funcional de ingesta de EnergiaAR.

Antes de ejecutarlo, verificar:

- Dependencias instaladas.
- Archivo .env configurado.
- PostgreSQL iniciado.
- Migraciones aplicadas.
- Archivo Excel disponible.

Actualmente el pipeline puede invocarse directamente
desde Python.

Abrir el intérprete:

```powershell
uv run --locked python
```

Desde el intérprete de Python, importar la configuración
y el pipeline:

```python
from pathlib import Path

from energia_ar.config import DatabaseSettings
from energia_ar.ingestion.cammesa.hourly_demand_pipeline import (
    ingest_hourly_demand,
)
```

Definir la configuración y la ubicación del archivo:

```python
settings = DatabaseSettings.from_env()

file_path = Path("data/bronze/cammesa/excel/Demanda Horaria por Provincia.xlsx")
```

Ejecutar:

```python
result = ingest_hourly_demand(settings, file_path)
print(result)
```

Salir del intérprete:

```python
exit()
```

### Resultado de referencia

Para la versión del archivo procesada durante el desarrollo
inicial se obtuvieron:

| Indicador | Resultado |
| --- | ---: |
| Estado | SUCCESS |
| Registros procesados | 739.200 |
| Registros cargados | 739.200 |
| Registros rechazados | 0 |
| Tiempo de ejecución observado | 10,92 segundos |

Los identificadores de archivos y ejecuciones pueden variar
entre las bases de datos de los integrantes.

Los tiempos dependerán del hardware y de la configuración
local.

Si se utiliza una versión más reciente del archivo, la cantidad
de registros y la cobertura temporal también podrán variar.

## Verificar los datos almacenados

Una vez finalizado el pipeline, pueden utilizarse consultas
SQL para comprobar los resultados.

### Total de registros

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "SELECT COUNT(*) FROM staging.hourly_demand;"
```

Resultado de referencia para una primera carga exitosa
sobre una tabla vacía:

```text
739200
```

### Cobertura temporal y geográfica

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "
SELECT
    COUNT(*) AS total_records,
    COUNT(DISTINCT province_name) AS provinces,
    COUNT(DISTINCT reporting_date) AS days,
    MIN(reporting_date) AS start_date,
    MAX(reporting_date) AS end_date
FROM staging.hourly_demand;
"
```

Resultado de referencia:

| Indicador | Resultado |
| --- | --- |
| total_records | 739200 |
| provinces | 22 |
| days | 1400 |
| start_date | 2023-01-01 |
| end_date | 2026-10-31 |

### Registros por provincia

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "
SELECT
    province_name,
    COUNT(*) AS total_records
FROM staging.hourly_demand
GROUP BY province_name
ORDER BY province_name;
"
```

Para la versión inicial del archivo se esperan
33.600 registros por provincia.

### Verificar ejecuciones

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "
SELECT
    run_id,
    file_id,
    pipeline_name,
    status,
    rows_read,
    rows_loaded,
    rows_rejected
FROM metadata.ingestion_runs
ORDER BY run_id DESC
LIMIT 10;
"
```

La consulta permite verificar los resultados de las
ejecuciones registradas.

### Verificar archivos registrados

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "SELECT * FROM metadata.source_files ORDER BY file_id DESC;"
```

Esta consulta permite inspeccionar las versiones de
archivos registradas.

## Verificar la idempotencia

Ejecutar nuevamente el pipeline utilizando exactamente
el mismo archivo.

El resultado esperado es una ejecución con estado:

```text
SKIPPED
```

La cantidad de registros en staging no deberá aumentar.

Consultar nuevamente:

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "SELECT COUNT(*) FROM staging.hourly_demand;"
```

Resultado de referencia:

```text
739200
```

Consultar el historial de ejecuciones:

```powershell
docker compose exec -T postgres psql -U energia_ar_admin -d energia_ar -c "
SELECT
    run_id,
    status,
    rows_read,
    rows_loaded
FROM metadata.ingestion_runs
ORDER BY run_id DESC
LIMIT 5;
"
```

Deberá existir una ejecución exitosa y una ejecución
posterior omitida para el mismo archivo y pipeline.

Esta validación demuestra que repetir secuencialmente
el procesamiento de la misma versión registrada
no genera cargas duplicadas.

Si el archivo cambia, el sistema podrá registrar y
procesar una nueva versión.

La consolidación de versiones será responsabilidad
de la capa core.

## Resolución de problemas frecuentes

| Síntoma | Comprobación o acción |
| --- | --- |
| `uv` no se reconoce | Verificar la instalación de uv y reiniciar PowerShell para actualizar `PATH`. |
| Docker no responde | Iniciar Docker Desktop y comprobar `docker compose ps`. |
| Puerto 5432 ocupado | Identificar el servicio que lo usa o cambiar `POSTGRES_PORT` en `.env`. |
| Error de autenticación | Comparar `.env` con la configuración del volumen existente; cambiar `.env` no altera usuarios ya creados. |
| Falta un schema o tabla | Revisar las migraciones aplicadas y ejecutar únicamente las pendientes en orden. |
| Falta el Excel original | Comprobar la ruta, el nombre y el origen indicados en [Fuentes de datos](data-sources.md). |
| La ejecución termina en `FAILED` | Consultar `metadata.ingestion_runs.error_message`, corregir la causa y revisar los datos de origen sin modificarlos. |
| La ejecución termina en `SKIPPED` | La misma versión y pipeline ya registran una ejecución `SUCCESS`; verificar `sha256` y el historial. |
| `uv sync --locked` falla | Verificar Python 3.12, conexión necesaria para obtener paquetes y que `uv.lock` coincida con `pyproject.toml`. |
| Pasan las pruebas unitarias pero fallan las de integración | Verificar PostgreSQL, credenciales y migraciones. No presentar la suite completa como aprobada hasta resolverlo. |

No eliminar volúmenes ni datos locales como primera medida de diagnóstico.

## Documentación relacionada

- [README](../README.md)
- [Arquitectura](architecture.md)
- [Fuentes de datos](data-sources.md)
- [Guía de ingesta](ingestion-guide.md)
