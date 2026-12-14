# EnergiaAR — Implementar un pipeline de ingesta

Esta guía acompaña la incorporación de un dataset desde su archivo original hasta una carga validada en Staging. Reutilizar los componentes compartidos y adaptar el contrato a la estructura del dataset. Las asignaciones individuales se coordinan dentro del equipo; la integración hacia Core y Analytics se coordina centralmente. Para ramas, commits, Pull Requests, dependencias y revisión, consultar el [flujo de desarrollo](development-workflow.md).

## Pipeline de referencia

El primer pipeline desarrollado corresponde al archivo:

Demanda Horaria por Provincia.xlsx

Este pipeline permite estudiar una implementación funcional
de los principales componentes de ingesta.

### Archivos de referencia

| Componente | Archivo |
| --- | --- |
| Perfilado | docs/data-profiling/hourly-demand-by-province.md |
| Migración SQL | migrations/0005_create_staging_hourly_demand.sql |
| Extractor | hourly_demand.py |
| Loader | hourly_demand_loader.py |
| Pipeline | hourly_demand_pipeline.py |
| Registro de archivos | file_registry.py |
| Gestión de ejecuciones | run_manager.py |

Enlaces al código fuente:

- [Extractor](../src/energia_ar/ingestion/cammesa/hourly_demand.py)
- [Loader](../src/energia_ar/ingestion/cammesa/hourly_demand_loader.py)
- [Pipeline](../src/energia_ar/ingestion/cammesa/hourly_demand_pipeline.py)
- [File Registry](../src/energia_ar/ingestion/file_registry.py)
- [Run Manager](../src/energia_ar/ingestion/run_manager.py)
- [Migración de staging](../migrations/0005_create_staging_hourly_demand.sql)
- [Perfilado del dataset](data-profiling/hourly-demand-by-province.md)
- [Pruebas automatizadas](../tests/)

### Resultados de referencia

El [perfilado del dataset](data-profiling/hourly-demand-by-province.md) registra los valores observados y las reglas de transformación. Los resultados y tiempos de otros pipelines dependen de cada archivo y deben verificarse con datos reales.

## Componentes compartidos

EnergiaAR dispone de componentes reutilizables que proporcionan
funcionalidades comunes a los diferentes pipelines.

| Componente | Responsabilidad |
| --- | --- |
| DatabaseSettings | Configuración de PostgreSQL |
| Database Connectivity | Administración de conexiones |
| File Registry | Registro y versionado de archivos |
| Run Manager | Auditoría de ejecuciones |
| Metadata | Persistencia de información de auditoría |
| Docker Compose | Infraestructura local |
| GitHub Actions | Integración continua |

Los nuevos pipelines deberán reutilizar estos componentes
cuando corresponda.

No se deberán crear implementaciones independientes de:

- Conexión a PostgreSQL.
- Cálculo y registro de hashes.
- Registro de archivos.
- Gestión del ciclo de vida de las ejecuciones.
- Configuración de credenciales.
- Tablas generales de auditoría.

Si un nuevo dataset requiere modificar un componente compartido,
el cambio deberá coordinarse previamente con el equipo.

## Identificar el dataset asignado

Antes de escribir código, se deberá comprender qué información
contiene el conjunto de datos y cuál es su propósito.

Registrar como mínimo:

- Identificador del dataset.
- Nombre original del archivo.
- Proveedor.
- URL de origen, cuando esté disponible.
- Tipo de información.
- Responsable.
- Prioridad.
- Estado de implementación.

Consultar el [catálogo de fuentes de datos](data-sources.md).

No comenzar a desarrollar sobre un dataset que ya se encuentre
asignado a otro integrante sin coordinación previa.

## Conservar el archivo original

Los archivos Excel de CAMMESA deberán ubicarse en:

```text
data/bronze/cammesa/excel/
```

Ejemplo:

```text
data/
└── bronze/
    └── cammesa/
        └── excel/
            ├── Demanda Horaria por Provincia.xlsx
            └── Nuevo Dataset.xlsx
```

Reglas:

- Conservar el nombre original cuando resulte posible.
- No modificar manualmente los datos.
- No eliminar filas o columnas del archivo original.
- No corregir valores directamente en Excel.
- No cambiar formatos únicamente para facilitar la lectura.
- No sobrescribir versiones anteriores sin respaldo.
- No modificar el archivo mientras está siendo procesado.

Las transformaciones necesarias deberán realizarse mediante
código Python o SQL versionado.

### Obtener información del archivo

Ejemplo desde PowerShell:

```powershell
Get-Item "data/bronze/cammesa/excel/Nuevo Dataset.xlsx" |
    Select-Object Name, Length, LastWriteTime
```

### Obtener el hash SHA-256

```powershell
Get-FileHash `
    "data/bronze/cammesa/excel/Nuevo Dataset.xlsx" `
    -Algorithm SHA256
```

El hash identifica el contenido del archivo.

El registro definitivo del archivo se realizará mediante el
componente File Registry durante la ejecución del pipeline.

No es necesario registrar manualmente el archivo en PostgreSQL
antes de ejecutar el pipeline.

### Control de versiones de archivos originales

Los archivos originales no deberán incorporarse automáticamente
al repositorio Git.

La distribución de estos archivos deberá respetar las condiciones
de utilización de la fuente y los acuerdos del equipo.

Verificar el estado de Git antes de realizar un commit.

## Realizar Data Profiling

El Data Profiling consiste en analizar las características,
estructura y calidad de un conjunto de datos antes de definir
su procesamiento.

Es una etapa obligatoria para incorporar nuevos datasets.

No se deberá diseñar una tabla de PostgreSQL ni desarrollar
el extractor sin comprender previamente los datos originales.

### Aspectos que deben analizarse

#### Estructura física

- Nombre del archivo.
- Formato.
- Tamaño.
- Cantidad de hojas.
- Nombre de las hojas.
- Filas de encabezados.
- Primera fila de datos.
- Columnas disponibles.
- Filas auxiliares.
- Celdas combinadas.
- Fórmulas.
- Totales y subtotales.

#### Características de los datos

- Tipos de datos.
- Cantidad de registros.
- Valores nulos.
- Valores vacíos.
- Valores duplicados.
- Valores mínimos y máximos.
- Valores negativos.
- Valores fuera de rango.
- Formatos de fechas.
- Unidades de medida.
- Cobertura temporal.
- Cobertura geográfica.
- Frecuencia de observación.

#### Características de negocio

- Qué representa cada registro.
- Qué entidades contiene el dataset.
- Cómo se identifican los registros.
- Qué columnas pueden formar una clave de negocio.
- Qué relaciones podrían existir con otros datasets.
- Qué reglas de consistencia pueden verificarse.
- Qué limitaciones presenta la información.

### Exploración inicial con Python

El siguiente ejemplo permite inspeccionar las hojas y una
muestra inicial de cada archivo Excel compatible con openpyxl.

Debe utilizarse únicamente como herramienta exploratoria.

```python
from pathlib import Path

from openpyxl import load_workbook

file_path = Path("data/bronze/cammesa/excel/Nuevo Dataset.xlsx")

workbook = load_workbook(
    filename=file_path,
    read_only=True,
    data_only=True,
)

try:
    for worksheet in workbook.worksheets:
        print("=" * 80)
        print(f"Sheet: {worksheet.title}")
        print(f"Max row: {worksheet.max_row}")
        print(f"Max column: {worksheet.max_column}")

        for row in worksheet.iter_rows(
            min_row=1,
            max_row=10,
            values_only=True,
        ):
            print(row)
finally:
    workbook.close()
```

Las dimensiones informadas por openpyxl deberán verificarse
cuando existan filas vacías, formatos residuales o estructuras
especiales dentro del archivo.

La opción data_only obtiene los valores almacenados de las
fórmulas, pero no ejecuta ni recalcula fórmulas de Excel.

Si el archivo utiliza un formato no compatible con openpyxl,
deberá evaluarse otra estrategia de lectura.

### Documentar el perfilado

Crear un archivo dentro de:

```text
docs/data-profiling/
```

Convención de nombres:

```text
docs/data-profiling/<dataset-name>.md
```

Ejemplo ilustrativo:

```text
docs/data-profiling/monthly-generation.md
```

Utilizar como referencia:

[Perfilado de demanda horaria por provincia](data-profiling/hourly-demand-by-province.md)

El documento deberá contener:

1. Identificación del dataset.
2. Origen de los datos.
3. Información del archivo.
4. Estructura de hojas.
5. Encabezados.
6. Diccionario de columnas.
7. Granularidad.
8. Cobertura temporal y geográfica.
9. Unidades de medida.
10. Análisis de calidad.
11. Transformaciones necesarias.
12. Reglas de validación.
13. Limitaciones.
14. Conclusiones.

El documento de perfilado deberá incluir resultados observados
sobre los datos reales y no únicamente supuestos.

## Definir el contrato de datos

Un contrato de datos establece qué estructura y comportamientos
se esperan de un conjunto de datos.

Permite detectar cambios inesperados y evitar que información
inválida ingrese al sistema.

El contrato podrá documentarse dentro del archivo de perfilado.

### Estructura mínima del contrato

| Elemento | Descripción |
| --- | --- |
| Dataset | Nombre del conjunto de datos |
| Hoja | Hoja esperada, cuando corresponda |
| Encabezados | Columnas requeridas |
| Granularidad | Qué representa un registro |
| Tipos de datos | Tipos esperados por columna |
| Nulabilidad | Columnas que admiten valores faltantes |
| Unidades | Unidades de medida |
| Clave de negocio | Identificación lógica de registros |
| Rango de valores | Límites válidos |
| Reglas de consistencia | Relaciones entre valores |
| Transformaciones | Cambios necesarios para la carga |
| Manejo de errores | Comportamiento ante datos inválidos |

### Ejemplo del pipeline de referencia

| Elemento | Demanda horaria |
| --- | --- |
| Hoja | Demanda por Provincia |
| Fila de encabezados | 4 |
| Fecha | Fecha de reporte válida |
| Hora | Entero entre 1 y 24 |
| Provincia | Nombre presente en el contrato del dataset |
| Demanda | Valor numérico finito y no negativo |
| Unidad | MWh |
| Granularidad transformada | Provincia, fecha y hora de reporte |
| Duplicados | No admitidos dentro de una misma ejecución |
| Consistencia | Total informado y suma provincial |
| Tolerancia | 0,01 MWh |
| Manejo de errores | Fail-fast |

No copiar estas reglas automáticamente a otros datasets.

Por ejemplo, determinados conjuntos de datos energéticos
podrían admitir valores negativos debido a la naturaleza
de la medición o a la convención de signos utilizada.

Las reglas deberán justificarse mediante el análisis de
la fuente y sus características de negocio.

## Diseñar la estructura de Staging

Cada dataset deberá contar con una estructura de almacenamiento
adecuada a su granularidad.

El diseño de staging deberá preservar la información necesaria
para realizar transformaciones posteriores.

### Principios de diseño

- Utilizar nombres descriptivos en inglés.
- Utilizar snake_case.
- Seleccionar tipos de datos apropiados.
- Definir restricciones de integridad.
- Conservar referencias de trazabilidad.
- Preservar las unidades de medida.
- Mantener la granularidad del dataset.
- Evitar transformaciones de negocio innecesarias.
- Evitar pérdida de información relevante.

### Tipos de datos de PostgreSQL

| Tipo | Uso recomendado |
| --- | --- |
| BIGINT | Identificadores o cantidades enteras grandes |
| INTEGER | Valores enteros |
| SMALLINT | Valores enteros de rango reducido |
| NUMERIC | Valores decimales de precisión definida o exacta |
| TEXT | Descripciones, nombres y códigos textuales |
| DATE | Fechas sin componente horario |
| TIMESTAMPTZ | Instantes temporales con zona horaria |
| BOOLEAN | Indicadores lógicos |
| JSONB | Estructuras JSON cuando esté justificado |

La selección definitiva deberá responder a las características
de cada columna.

Los códigos que puedan contener ceros iniciales deberán tratarse
como identificadores textuales cuando corresponda.

No convertir automáticamente todos los códigos en números.

### Trazabilidad mínima

Cada tabla de staging deberá conservar una referencia
a la ejecución de ingesta correspondiente.

Cuando resulte aplicable, también deberá conservar:

- Número de fila de origen.
- Identificadores originales.
- Fecha de carga.
- Claves necesarias para detectar duplicados.

Los campos y restricciones deberán mantener compatibilidad
con las estructuras compartidas de metadata.

### Tratamiento de versiones

Staging podrá contener observaciones provenientes de
diferentes versiones de un mismo archivo.

La detección de duplicados dentro de una ejecución y
la consolidación de versiones son problemas diferentes.

La consolidación definitiva de claves de negocio será
responsabilidad de core.

No sobrescribir automáticamente registros históricos
de staging durante una nueva ingesta.

## Crear una migración SQL

Las nuevas estructuras de base de datos deberán incorporarse
mediante archivos SQL versionados.

Directorio:

```text
migrations/
```

Convención de nombres:

```text
NNNN_create_staging_<dataset>.sql
```

Ejemplo ilustrativo:

```text
0009_create_staging_monthly_generation.sql
```

El número 0009 es únicamente un ejemplo; comprobar las migraciones actuales y coordinar la numeración antes de crear una nueva.

La numeración definitiva deberá acordarse previamente con
el responsable de la arquitectura del proyecto.

### Revisar las migraciones existentes

```powershell
Get-ChildItem migrations -Filter *.sql |
    Sort-Object Name |
    Select-Object Name
```

### Ejemplo conceptual

La siguiente estructura representa una tabla de staging
para un dataset hipotético.

No debe copiarse directamente sin adaptar sus columnas,
tipos y restricciones al contrato de datos real.

```sql
CREATE TABLE staging.example_dataset (
    staging_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    run_id BIGINT NOT NULL
        REFERENCES metadata.ingestion_runs(run_id),

    source_row_number INTEGER NOT NULL
        CHECK (source_row_number > 0),

    reporting_date DATE NOT NULL,

    entity_code TEXT NOT NULL,

    measured_value NUMERIC NOT NULL,

    loaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_example_dataset_run_business_key
        UNIQUE (run_id, reporting_date, entity_code)
);
```

Antes de utilizar esta estructura, revisar los tipos,
restricciones y convenciones de las migraciones existentes.

La clave única del ejemplo solo resulta válida si la
granularidad real corresponde a fecha y entidad.

### Aplicar la nueva migración

Ejemplo desde PowerShell:

```powershell
$migration = "migrations/0009_create_staging_monthly_generation.sql"

Get-Content -Raw -LiteralPath $migration |
    docker compose exec -T postgres psql `
        -U energia_ar_admin `
        -d energia_ar `
        --set=ON_ERROR_STOP=1 `
        --single-transaction

if ($LASTEXITCODE -ne 0) {
    throw "Migration failed: $migration"
}
```

Adaptar el nombre de la migración al archivo real.

Si se utilizan credenciales locales diferentes, adaptar
también el usuario y nombre de la base de datos.

La migración deberá ejecutarse inicialmente sobre una
base de datos local de desarrollo.

### Reglas de colaboración

- No modificar arbitrariamente migraciones integradas a main.
- No reutilizar números de migraciones asignados.
- No eliminar estructuras utilizadas por otros pipelines.
- No utilizar DROP TABLE como estrategia habitual de actualización.
- Coordinar los cambios sobre schemas compartidos.
- Verificar que las migraciones funcionen sobre una base nueva.

## Implementar el modelo de registros

Cada extractor deberá producir registros con una estructura
claramente definida.

Se recomienda utilizar dataclasses cuando resulten apropiadas.

Ejemplo conceptual:

```python
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class ExampleRecord:
    source_row_number: int
    reporting_date: date
    entity_code: str
    measured_value: Decimal
```

Este ejemplo representa un dataset hipotético.

Los atributos deberán ajustarse al contrato de datos real.

### Beneficios

- Tipado explícito.
- Estructura consistente.
- Facilidad de validación.
- Mejor integración con Mypy.
- Separación entre datos y lógica.
- Facilidad de pruebas automatizadas.

No todos los datasets requieren exactamente el mismo modelo.

## Implementar el extractor

El extractor es responsable de leer los datos originales,
validar su contenido y producir registros estructurados.

Ubicación de referencia para datasets de CAMMESA:

```text
src/energia_ar/ingestion/cammesa/<dataset>.py
```

### Responsabilidades

- Abrir el archivo original.
- Validar el formato.
- Identificar las hojas requeridas.
- Validar los encabezados.
- Interpretar las filas.
- Convertir los tipos de datos.
- Aplicar reglas de calidad.
- Detectar duplicados.
- Realizar transformaciones necesarias.
- Producir registros estructurados.
- Cerrar correctamente los recursos utilizados.

### Responsabilidades que no corresponden al extractor

El extractor no deberá:

- Crear conexiones innecesarias a PostgreSQL.
- Registrar directamente ejecuciones de ingesta.
- Confirmar transacciones.
- Implementar nuevamente el File Registry.
- Ejecutar directamente el dashboard.
- Modificar el archivo original.

### Procesamiento progresivo

Cuando el tamaño y formato del archivo lo permitan,
se recomienda utilizar iteradores y generadores.

El extractor deberá evitar cargar innecesariamente
todos los registros transformados en memoria.

Estructura conceptual:

```python
from collections.abc import Iterator
from pathlib import Path


def extract_example_dataset(
    file_path: Path,
) -> Iterator[ExampleRecord]:
    # Abrir el archivo.
    # Validar su estructura.
    # Procesar cada fila.
    # Emitir registros mediante yield.
    raise NotImplementedError
```

Este fragmento representa únicamente la interfaz conceptual.

No constituye un extractor funcional y requiere una
implementación específica para el dataset asignado.

### Transformaciones

Las transformaciones dependerán del dataset.

Ejemplos:

- Conversión de fechas.
- Conversión de tipos numéricos.
- Interpretación de códigos.
- Transformación Unpivot.
- Separación de columnas.
- Normalización de valores.
- Tratamiento de filas auxiliares.

No aplicar transformaciones que alteren el significado
de la información sin documentar su justificación.

### Validación de fórmulas

openpyxl no ejecuta fórmulas de Excel.

Si el procesamiento depende de valores calculados,
deberá verificarse que estos se encuentren disponibles
en el archivo original.

La ausencia de valores calculados no deberá tratarse
automáticamente como un cero.

## Implementar las validaciones

Las validaciones deberán derivarse del contrato de datos.

Se recomienda separar conceptualmente los siguientes controles.

### Validaciones estructurales

- Archivo compatible.
- Hoja requerida disponible.
- Encabezados esperados.
- Columnas obligatorias.
- Estructura consistente.

### Validaciones de tipos

- Fechas válidas.
- Números válidos.
- Códigos válidos.
- Valores booleanos válidos.
- Ausencia de valores no finitos cuando corresponda.

### Validaciones de negocio

- Rangos permitidos.
- Unidades de medida.
- Consistencia entre columnas.
- Claves de negocio.
- Totales y subtotales.
- Relaciones entre entidades.
- Cobertura temporal.

### Validaciones de duplicados

Definir qué conjunto de atributos identifica
una observación dentro del dataset.

La detección de duplicados deberá respetar su granularidad.

No eliminar registros duplicados silenciosamente.

Cuando se detecten duplicados, deberá establecerse si:

- Representan observaciones legítimas.
- Constituyen errores del origen.
- Corresponden a una granularidad mal definida.
- Requieren una regla específica de consolidación.

### Manejo de valores faltantes

Los valores faltantes deberán analizarse según
el significado de cada columna.

No sustituir automáticamente valores faltantes por:

- Cero.
- Cadenas vacías.
- Fechas arbitrarias.
- Identificadores inventados.

La estrategia adoptada deberá documentarse.

### Estrategia ante errores

El pipeline de referencia utiliza una estrategia fail-fast.

Si se detecta una inconsistencia que impide garantizar
la calidad de los datos, se interrumpe la ingesta.

Los registros parciales se revierten y la ejecución
se registra como FAILED.

La incorporación de estrategias de cuarentena o
procesamiento parcial deberá coordinarse previamente.

## Implementar el Loader

El loader es responsable de almacenar los registros
previamente procesados en PostgreSQL.

Ubicación de referencia:

```text
src/energia_ar/ingestion/cammesa/<dataset>_loader.py
```

### Responsabilidades

- Recibir registros estructurados.
- Recibir la conexión de PostgreSQL.
- Asociar los registros con el run_id correspondiente.
- Ejecutar las operaciones de carga.
- Informar la cantidad de registros cargados.
- Propagar errores al pipeline.

### Carga masiva

Para grandes volúmenes de datos se recomienda evaluar
PostgreSQL COPY mediante Psycopg 3.

El pipeline de demanda horaria utiliza este mecanismo
para evitar una sentencia INSERT independiente por registro.

Consultar:

[Loader de demanda horaria](../src/energia_ar/ingestion/cammesa/hourly_demand_loader.py)

No utilizar concatenación de valores para construir
sentencias SQL de manera insegura.

Cuando se utilicen consultas parametrizadas, los valores
deberán enviarse mediante los mecanismos de Psycopg.

### Administración de transacciones

El loader no deberá confirmar la transacción cuando
el pipeline sea responsable de administrarla.

La carga de datos y la actualización del estado SUCCESS
deberán mantener coherencia transaccional.

Si la carga falla, el pipeline deberá poder revertir
las operaciones realizadas.

## Implementar el Pipeline

El pipeline coordina el proceso completo de ingesta.

Ubicación de referencia:

```text
src/energia_ar/ingestion/cammesa/<dataset>_pipeline.py
```

### Flujo esperado

```mermaid
flowchart TD
    A[Recibir configuracion y archivo] --> B[Registrar version del archivo]
    B --> C[Aplicar protocolo de concurrencia]
    C --> D{Version procesada exitosamente}

    D -->|Si| E[Registrar SKIPPED]
    D -->|No| F[Registrar RUNNING]

    F --> G[Extraer y validar registros]
    G --> H[Cargar registros en staging]

    H -->|Exito| I[Registrar SUCCESS]
    I --> J[Confirmar transaccion]

    G -->|Error| K[Rollback]
    H -->|Error| K

    K --> L[Registrar FAILED]
    L --> M[Conservar auditoria]
```

Este diagrama representa el flujo de referencia.

La implementación deberá respetar los límites transaccionales,
el protocolo de bloqueo y las interfaces de los componentes
compartidos existentes.

### File Registry

Reutilizar:

[file_registry.py](../src/energia_ar/ingestion/file_registry.py)

Este componente permite identificar el archivo y registrar
su correspondiente versión mediante SHA-256.

No se deberá implementar nuevamente el registro de archivos
para cada dataset.

### Run Manager

Reutilizar:

[run_manager.py](../src/energia_ar/ingestion/run_manager.py)

Funciones de referencia:

- has_successful_run()
- start_ingestion_run()
- complete_ingestion_run()
- fail_ingestion_run()
- skip_ingestion_run()

Antes de invocar estas funciones, revisar sus firmas,
tipos de parámetros y comportamiento en el código existente.

### Identificador del pipeline

Cada pipeline deberá utilizar un nombre estable y descriptivo.

Ejemplos ilustrativos:

```text
cammesa_monthly_generation
cammesa_regional_demand
cammesa_energy_exchanges
```

Los nombres deberán coordinarse para evitar conflictos
y mantener consistencia con los pipelines existentes.

No cambiar arbitrariamente el identificador de un pipeline
ya utilizado, porque participa en la identificación de
ejecuciones anteriores.

### Idempotencia

Si una misma versión registrada del archivo ya fue
procesada exitosamente por el mismo pipeline, deberá
omitirse su reprocesamiento innecesario.

La nueva ejecución deberá registrarse como SKIPPED.

Si el contenido del archivo cambia, podrá registrarse
una nueva versión para su procesamiento.

Esto no garantiza por sí mismo la consolidación de datos
de negocio provenientes de versiones diferentes.

### Manejo de concurrencia

Los nuevos pipelines deberán revisar y respetar la
estrategia de concurrencia del pipeline de referencia.

No reemplazar el protocolo compartido de bloqueo por
una simple consulta de existencia sin analizar posibles
condiciones de carrera.

Las garantías específicas de concurrencia deberán
respaldarse mediante pruebas.

### Manejo de errores

Ante una excepción durante la carga:

- Revertir los cambios parciales.
- Conservar el registro de ejecución correspondiente.
- Registrar el estado FAILED cuando corresponda.
- Registrar información útil sobre el error.
- Propagar o informar el fallo según el contrato del pipeline.

No ocultar excepciones únicamente para mostrar
un resultado exitoso.

No registrar contraseñas ni información sensible
dentro de mensajes de error.

### Métricas

Cada ejecución deberá informar métricas consistentes
con el comportamiento del pipeline.

Entre ellas:

- Registros leídos.
- Registros cargados.
- Registros rechazados.
- Estado final.
- Identificador del archivo.
- Identificador de ejecución.

En datasets que requieran transformaciones como Unpivot,
la cantidad de registros emitidos puede ser diferente
de la cantidad de filas físicas del archivo.

La interpretación de las métricas deberá documentarse.

## Implementar pruebas unitarias

Las pruebas unitarias deberán verificar el comportamiento
de componentes individuales.

Ubicación:

```text
tests/unit/
```

Convención de referencia:

```text
test_<dataset>.py
```

### Casos mínimos recomendados

| Caso | Resultado esperado |
| --- | --- |
| Archivo válido | Registros correctamente extraídos |
| Hoja inexistente | Error controlado |
| Encabezados incorrectos | Error controlado |
| Fecha inválida | Rechazo según contrato |
| Valor numérico inválido | Rechazo según contrato |
| Valor faltante obligatorio | Error controlado |
| Clave duplicada | Comportamiento definido |
| Transformación requerida | Resultado correcto |
| Archivo vacío | Comportamiento definido |
| Valores límite | Validación correcta |

Los casos deberán adaptarse a las características reales
del dataset.

### Archivos de prueba

Se recomienda generar archivos Excel sintéticos pequeños
cuando resulte apropiado.

Estos archivos permiten:

- Reproducir casos específicos.
- Controlar el contenido de las pruebas.
- Probar escenarios de error.
- Evitar depender de archivos históricos grandes.
- Reducir el tiempo de ejecución.

Los archivos reales completos de CAMMESA no deberán ser
un requisito obligatorio para ejecutar toda la suite
de pruebas automatizadas.

### Ejecución

```powershell
uv run --locked pytest -m unit
```

Para ejecutar un archivo específico:

```powershell
uv run --locked pytest tests/unit/test_example_dataset.py -v
```

Adaptar la ruta al nombre real del archivo de pruebas.

## Implementar pruebas de integración

Las pruebas de integración deberán verificar la interacción
entre el pipeline y PostgreSQL.

Ubicación:

```text
tests/integration/
```

### Casos recomendados

- Registro correcto del archivo.
- Creación de una ejecución.
- Carga de registros en staging.
- Asociación mediante run_id.
- Persistencia correcta de valores.
- Registro de estado SUCCESS.
- Reprocesamiento de la misma versión.
- Registro de estado SKIPPED.
- Procesamiento de una nueva versión.
- Registro de errores.
- Rollback de cargas fallidas.
- Cumplimiento de restricciones SQL.

También deberán evaluarse casos de concurrencia cuando
el comportamiento del pipeline lo requiera.

### Aislamiento

Las pruebas deberán ejecutarse sobre una base de datos
destinada al desarrollo o testing.

No deberán utilizar bases productivas.

Cuando una prueba confirme transacciones, deberá limpiar
los datos de prueba generados de manera controlada.

No eliminar indiscriminadamente registros de otras
ejecuciones o pipelines.

### Ejecución

Verificar que PostgreSQL se encuentre disponible:

```powershell
docker compose ps
```

Ejecutar:

```powershell
uv run --locked pytest -m integration
```

Las migraciones requeridas deberán encontrarse aplicadas.

## Ejecutar el pipeline con datos reales

Una vez aprobadas las pruebas automatizadas, deberá
ejecutarse el pipeline utilizando el archivo real asignado.

Verificar previamente:

- Archivo original disponible.
- Configuración de entorno correcta.
- PostgreSQL iniciado.
- Migración correspondiente aplicada.
- Extractor implementado.
- Loader implementado.
- Pipeline implementado.
- Pruebas satisfactorias.

La ejecución deberá realizarse mediante la interfaz
pública definida por el pipeline.

Consultar como referencia:

[Guía de instalación — Ejecución del pipeline](getting-started.md#ejecutar-el-pipeline-hasta-core)

Registrar:

- Nombre del archivo.
- Hash SHA-256.
- Identificador de ejecución.
- Estado obtenido.
- Cantidad de registros procesados.
- Cantidad de registros cargados.
- Cantidad de registros rechazados.
- Tiempo observado.
- Errores identificados.

No presentar una carga como exitosa únicamente porque
el programa terminó sin mostrar una excepción.

Los resultados deberán comprobarse mediante consultas SQL.

## Validar los resultados mediante SQL

La validación deberá considerar la estructura real
del dataset y los resultados esperados del perfilado.

Los siguientes ejemplos utilizan nombres hipotéticos.

### Cantidad de registros

```sql
SELECT COUNT(*)
FROM staging.example_dataset
WHERE run_id = 123;
```

Reemplazar la tabla y el identificador de ejecución
por los valores reales.

### Cobertura temporal

```sql
SELECT
    MIN(reporting_date) AS start_date,
    MAX(reporting_date) AS end_date,
    COUNT(DISTINCT reporting_date) AS total_days
FROM staging.example_dataset
WHERE run_id = 123;
```

Esta consulta resulta aplicable únicamente cuando
el dataset contiene una columna reporting_date.

### Detección de duplicados

```sql
SELECT
    reporting_date,
    entity_code,
    COUNT(*) AS repetitions
FROM staging.example_dataset
WHERE run_id = 123
GROUP BY
    reporting_date,
    entity_code
HAVING COUNT(*) > 1;
```

La agrupación deberá adaptarse a la clave de negocio
del dataset real.

### Verificación de valores

```sql
SELECT
    MIN(measured_value) AS minimum_value,
    MAX(measured_value) AS maximum_value,
    COUNT(*) AS total_records
FROM staging.example_dataset
WHERE run_id = 123;
```

Comparar los resultados con los valores observados
durante el perfilado.

### Verificación de auditoría

```sql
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
```

### Validaciones adicionales

Según el dataset, podrán realizarse:

- Comparación de totales.
- Comparación de registros por entidad.
- Detección de valores nulos.
- Verificación de rangos.
- Verificación de unidades.
- Análisis de períodos faltantes.
- Comparación con el archivo original.

No utilizar únicamente COUNT(*) como evidencia
de calidad de los datos.

## Verificar la idempotencia

Ejecutar nuevamente el mismo pipeline utilizando
exactamente la misma versión del archivo.

El resultado esperado es:

```text
SKIPPED
```

Verificar:

- No se generaron registros adicionales en staging.
- Se registró una nueva ejecución omitida.
- Se mantuvo la referencia al archivo registrado.
- La carga exitosa anterior permanece disponible.

Documentar la cantidad de registros antes y después
de repetir la ejecución.

También deberá verificarse, mediante pruebas controladas,
que una versión diferente del archivo pueda identificarse
y procesarse cuando corresponda.

## Verificar la integridad transaccional

El pipeline deberá demostrar que una carga fallida
no deja registros parciales confirmados.

Utilizar un archivo sintético o un escenario de prueba
controlado para provocar una validación incorrecta
durante el procesamiento.

Resultado esperado:

- La ejecución finaliza con error.
- Se realiza rollback de la carga correspondiente.
- No permanecen registros parciales de esa ejecución.
- El estado FAILED queda registrado cuando el error
  ocurre dentro del ciclo de vida auditado.
- Las ejecuciones exitosas anteriores no se modifican.

No alterar manualmente el archivo original de CAMMESA
para realizar esta prueba.

## Ejecutar controles de calidad

Antes de publicar los cambios, ejecutar:

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest --cov=energia_ar --cov-report=term-missing
```

Si existen problemas de formato:

```powershell
uv run --locked ruff format .
```

Revisar los cambios generados antes de continuar.

Los errores detectados deberán resolverse de manera
justificada.

No deshabilitar reglas de Ruff, controles de Mypy
o pruebas únicamente para aprobar GitHub Actions.

No establecer exclusiones de cobertura sin una
justificación técnica.

La cobertura deberá utilizarse como herramienta
para identificar comportamientos no probados.

## Actualizar la documentación

Cada nuevo pipeline deberá incluir documentación técnica.

Como mínimo:

- Archivo de Data Profiling.
- Contrato de datos.
- Referencia a la migración.
- Referencia a los módulos implementados.
- Instrucciones de ejecución.
- Resultados de la primera ingesta real.
- Validación de idempotencia.
- Limitaciones identificadas.
- Actualización del catálogo de datasets.

El catálogo centralizado se encuentra en:

[Fuentes de datos](data-sources.md)

La documentación deberá diferenciar claramente
los componentes implementados de los planificados.

## Definición de terminado

Una contribución de ingesta se considerará terminada
cuando cumpla los siguientes criterios.

### Dataset y documentación

- [ ] Dataset asignado.
- [ ] Archivo original identificado.
- [ ] Origen documentado.
- [ ] Hash SHA-256 obtenido.
- [ ] Data Profiling completado.
- [ ] Granularidad definida.
- [ ] Diccionario de columnas documentado.
- [ ] Unidades de medida identificadas.
- [ ] Contrato de datos definido.
- [ ] Limitaciones documentadas.

### Base de datos

- [ ] Número de migración coordinado.
- [ ] Tabla de staging diseñada.
- [ ] Migración SQL implementada.
- [ ] Tipos de datos apropiados.
- [ ] Restricciones de integridad definidas.
- [ ] Referencia a la ejecución de ingesta.
- [ ] Migración ejecutada correctamente.

### Código

- [ ] Modelo de registros implementado.
- [ ] Extractor implementado.
- [ ] Validaciones implementadas.
- [ ] Loader implementado.
- [ ] Pipeline implementado.
- [ ] File Registry reutilizado.
- [ ] Run Manager reutilizado.
- [ ] Manejo de errores implementado.
- [ ] Límites transaccionales respetados.

### Pruebas y validaciones

- [ ] Pruebas unitarias implementadas.
- [ ] Pruebas de integración implementadas.
- [ ] Carga real ejecutada.
- [ ] Registros almacenados verificados.
- [ ] Métricas de auditoría verificadas.
- [ ] Idempotencia comprobada.
- [ ] Rollback comprobado.
- [ ] Validaciones de negocio ejecutadas.
- [ ] Ruff aprobado.
- [ ] Formato aprobado.
- [ ] Mypy aprobado.
- [ ] Pytest aprobado.

### Colaboración

- [ ] Catálogo de datasets actualizado.
- [ ] Cambios revisados localmente.
- [ ] Ausencia de archivos sensibles.
- [ ] Commit descriptivo.
- [ ] Rama publicada.
- [ ] Pull Request creado.
- [ ] GitHub Actions aprobado.
- [ ] Revisión completada.
- [ ] Cambios incorporados a main.

## Georef, Core y comando de referencia

El flujo actual no termina en Staging. `ingest_provinces` registra la versión SHA-256 del JSON oficial, valida exactamente 24 códigos y nombres, y carga `core.provinces` con auditoría e idempotencia. `load_cammesa_province_aliases` registra 22 equivalencias de nombres CAMMESA con códigos Georef en `core.province_aliases`; rechaza códigos oficiales faltantes y sólo actualiza equivalencias modificadas. No se infiere demanda cero para las jurisdicciones sin serie.

`transform_hourly_demand` selecciona registros de ejecuciones `SUCCESS` de CAMMESA y del pipeline correspondiente. Exige que todos los nombres tengan equivalencia, rechaza duplicados canónicos en una ejecución, elige la última versión por `finished_at`, `run_id` y `staging_id`, conserva observaciones no reemplazadas y usa `INSERT ... ON CONFLICT` para evitar escrituras idénticas. `core.hourly_demand.staging_id` conserva el linaje hacia Staging y Metadata. La [arquitectura](architecture.md#geografía-y-normalización-core) documenta transacción, bloqueo y claves.

Desde la raíz del proyecto, con migraciones 0001–0010 y los archivos originales de Georef y demanda horaria disponibles:

```powershell
uv run --locked python scripts/run_pipeline.py
uv run --locked python scripts/run_pipeline.py --help
```

El script acepta `--georef-file` y `--cammesa-file`, comprueba archivos y conectividad, y ejecuta Georef, CAMMESA, equivalencias y Core. Las dos últimas etapas comparten transacción; una falla devuelve código 1. La segunda ejecución de los archivos ya procesados registra `SKIPPED` y no reescribe Core si no cambió el origen. Se trata de una orquestación **manual hasta Core**: no ejecuta la carga o conciliación de Analytics y no sustituye un scheduler.

La validación histórica con una única versión exitosa obtuvo 24 jurisdicciones, 22 equivalencias y 739.200 observaciones Core, sin diferencias de fecha, hora, demanda o mapeo frente a Staging. Al acumular versiones superpuestas, comparar todo Staging con Core deja de ser una regla válida: verificar el conjunto seleccionado por la transformación. Para un nuevo dataset, definir la clave natural, la política de versiones, el linaje y sus pruebas antes de diseñar la integración Core. Coordinar los cambios de Core y Analytics con sus responsables; no reutilizar directamente las reglas de demanda horaria para archivos de otra granularidad.

## Referencias

- [Arquitectura y límites técnicos](architecture.md)
- [Perfilado de demanda horaria](data-profiling/hourly-demand-by-province.md)
- [Instalación y validación local](getting-started.md)
- [Flujo de desarrollo colaborativo](development-workflow.md)
