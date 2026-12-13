# Propuesta de orquestación configurable

**Estado: diseño para una rama posterior.** Los comandos y el archivo TOML de esta página son ejemplos, no interfaces implementadas. La carga horaria de Analytics ya está publicada como SQL independiente; la refactorización podrá integrarla después de incorporar los pipelines. No cambia ahora `scripts/run_pipeline.py`, su contrato, ni los comandos mensuales independientes.

## Punto de partida y objetivo

Hoy `scripts/run_pipeline.py` valida los archivos de Georef y demanda horaria, comprueba PostgreSQL y ejecuta Georef, equivalencias y demanda horaria hasta Core. Acepta `--georef-file` y `--cammesa-file`; no aplica migraciones ni carga Analytics. Balance Mensual tiene dos entradas independientes: `scripts/run_monthly_balance_pipeline.py` para ingesta y Core, y `scripts/run_monthly_balance_analytics.py` para Analytics. La [guía mensual](monthly-balance-pipeline.md) describe sus contratos y validación.

El objetivo es incorporar un dataset mediante su implementación, un registro y configuración declarativa, sin añadir `--include-<dataset>` ni otro argumento específico a la CLI por cada archivo CAMMESA. Python 3.12, requerido por el proyecto, permite leer `config/pipelines.toml` con `tomllib` de la biblioteca estándar. No se propone Airflow, Prefect, Dagster ni un servicio adicional.

## Modelo propuesto

Separar **dataset** (identificador estable, por ejemplo `monthly_balance`) de **tarea** (dataset y capa alcanzada). Un adaptador registrado expone las tareas que ya implementa y traduce sus resultados al formato común; el registro no descubre ni ejecuta código indicado libremente por TOML. El archivo declarativo selecciona adaptadores conocidos, archivos de origen, estado habilitado, perfiles y dependencias. Las rutas relativas se resuelven desde la raíz del repositorio, no desde el directorio de invocación.

```toml
# Ejemplo de diseño; no existe todavía como configuración operativa.
[profiles.mvp]
datasets = ["georef", "hourly_demand"]
target_layer = "core"

[profiles.full]
datasets = ["georef", "hourly_demand", "monthly_balance"]
target_layer = "analytics"

[datasets.georef]
adapter = "georef"
enabled = true
source_file = "data/bronze/georef/json/provincias.json"

[datasets.hourly_demand]
adapter = "hourly_demand"
enabled = true
source_file = "data/bronze/cammesa/excel/Demanda Horaria por Provincia.xlsx"
depends_on = ["georef"]

[datasets.monthly_balance]
adapter = "monthly_balance"
enabled = true
source_file = "data/bronze/cammesa/excel/Balance Mensual.xlsx"
```

El ejemplo `full` apunta a Analytics para las dos mediciones energéticas; Georef termina en Core porque es una dependencia geográfica sin hechos Analytics propios. La carga horaria existe como [SQL independiente](../sql/analytics/load_star_schema.sql), pero todavía no es una tarea del orquestador principal. Una selección directa de un dataset hacia una capa que no soporta debe rechazarse con un error claro; una dependencia alcanza solamente la capa que necesita su consumidor. `depends_on` indica que el Core horario necesita el catálogo y las equivalencias de Georef. Balance Mensual no depende del Core horario ni de Georef. Las dependencias entre tareas de un mismo dataset son implícitas: Analytics mensual requiere Core mensual; Core mensual requiere su ingesta. Al agregar otra dependencia compartida, se ejecuta una sola vez por plan.

El Pipeline Registry será un mapa explícito de ID a adaptador, con identificadores únicos y estables. Cada adaptador declara capas soportadas (`core`, `analytics` cuando exista), prerrequisitos, función de ejecución y conversión de resultados. La capa `core` incluye Bronze/Metadata/Staging/Core conforme al pipeline actual; `analytics` extiende ese recorrido. Para una tarea que ya tiene Core disponible, el diseño puede permitir cargar Analytics sin releer el archivo si el adaptador y el modo solicitado lo admiten; esa semántica deberá fijarse en la implementación y en las pruebas. El TOML no contendrá contraseñas ni rutas a código ejecutable. Las credenciales seguirán en el entorno.

## Interfaz propuesta

```powershell
uv run --locked python scripts/run_pipeline.py
uv run --locked python scripts/run_pipeline.py --profile full
uv run --locked python scripts/run_pipeline.py --dataset monthly_balance
uv run --locked python scripts/run_pipeline.py --target-layer analytics
uv run --locked python scripts/run_pipeline.py --list-datasets
uv run --locked python scripts/run_pipeline.py --dry-run
```

Son ejemplos para evaluar en la rama de refactorización. La invocación sin argumentos debe conservar el comportamiento vigente hasta Core con Georef y demanda horaria. `--profile` elige un conjunto predefinido; `--dataset` acepta un ID registrado y puede repetirse o aceptar una lista, decisión pendiente. `--target-layer` fija el límite de ejecución. Al combinar perfil y selección explícita habrá que definir una regla única y documentada; se propone que `--dataset` reemplace la lista del perfil, mientras que las dependencias necesarias se agregan automáticamente. `--list-datasets` informa ID, disponibilidad, capas y perfiles sin conectarse a PostgreSQL. Los argumentos de rutas actuales deben seguir funcionando para el flujo legado, con precedencia explícita sobre las rutas TOML; los comandos mensuales actuales permanecen como puntos de entrada compatibles.

## Planificación, validación y ejecución

1. Cargar TOML con `tomllib`, validar sintaxis, secciones, tipos, IDs, duplicados, perfiles, referencias y rutas. Rechazar claves desconocidas para detectar errores de escritura. Comprobar que cada `adapter` existe en el registro y que sus capacidades coinciden con el plan solicitado.
2. Resolver perfil o selección explícita, expandir dependencias y tareas por capa. Rechazar datasets deshabilitados cuando se seleccionen directamente o los requiera una dependencia; mostrar el camino que los solicita. Rechazar dependencias inexistentes, auto dependencias y ciclos con la ruta del ciclo.
3. Ordenar topológicamente con desempate estable por orden de configuración o ID, documentado y probado. Ejecutar una dependencia compartida una sola vez. La planificación no debe depender del orden accidental de un `set` o del sistema de archivos.
4. Antes de la primera escritura, comprobar archivos requeridos del plan, conexión y migraciones necesarias. Una ruta inexistente debe identificar dataset y ruta. La ausencia de un archivo de un dataset no seleccionado no bloquea el plan. No aplicar migraciones implícitamente: conservar el procedimiento de instalación existente.
5. Ejecutar tareas en orden y conservar los límites transaccionales e idempotencia de sus implementaciones actuales. El orquestador no debe duplicar lógica de parsing, `COPY`, `ON CONFLICT`, Run Manager ni conciliación. Ante una excepción, registrar dataset, tarea y causa, detener las tareas dependientes y terminar con código distinto de cero. Las tareas ya confirmadas conservan su estado; no se promete una transacción global entre datasets.
6. Emitir por tarea ID, capa, estado (`SUCCESS`, `SKIPPED` o `FAILED`), duración y contadores disponibles; al final, resumen con ejecutadas, omitidas, fallidas y no iniciadas. No interpretar `SKIPPED` como error. Mantener `run_id` y linaje de Metadata donde existan, y añadir correlación de ejecución para los logs sin cambiar la semántica de cada pipeline.

`--dry-run` valida la configuración y presenta el plan, rutas y comprobaciones previstas **sin leer archivos de datos, conectarse a PostgreSQL, crear registros ni aplicar migraciones**. Puede señalar que una ruta no existe mediante una comprobación local de existencia, pero no debe ejecutar extracción o transformaciones. Por eso el plan no garantiza que el archivo sea válido ni que la base esté disponible. `--list-datasets` y `--dry-run` no deben producir efectos secundarios.

## Adaptación incremental y criterios de aceptación

Primero fijar pruebas del comportamiento actual de `scripts/run_pipeline.py`. Después introducir lector y validador TOML, registro de adaptadores y planificador como módulos independientes. Envolver las funciones horarias y mensuales existentes con adaptadores finos e incorporar la carga y conciliación horarias ya publicadas. Por último, conectar la CLI genérica, conservar los flags de rutas y las entradas mensuales, y probar los dos modos contra una base aislada.

La implementación futura se considerará lista cuando: la invocación sin flags conserve los resultados horarios actuales; un dataset nuevo necesite sólo implementación, registro y configuración; selección, perfiles y capas produzcan un plan determinista; ciclos, datasets deshabilitados, archivos faltantes y capas no soportadas fallen con mensajes precisos; `dry-run` no cambie archivos ni base; una falla detenga dependientes y deje resultados individuales y resumen; y las reejecuciones preserven la idempotencia de cada pipeline. Ninguna de estas capacidades se presenta como disponible en la rama de Balance Mensual.
