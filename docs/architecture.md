# EnergiaAR — Arquitectura técnica

Esta guía documenta las decisiones de arquitectura y distingue el pipeline implementado de los componentes objetivo. CAMMESA es la fuente energética principal; Georef aporta el catálogo geográfico y Open-Meteo se considera para una ampliación posterior. El inventario de datasets se mantiene en [Fuentes de datos](data-sources.md).

## Arquitectura general

### Arquitectura objetivo

El siguiente diagrama representa la arquitectura prevista para EnergiaAR.

```mermaid
flowchart TD
    A[CAMMESA - Datos energeticos] --> C[Bronze - Datos originales]
    B[Georef - Datos geograficos] --> C

    C --> D[Python - Extraccion y validacion]
    D --> E[Transformacion de datos]
    E --> F[PostgreSQL - Carga]
    F --> G[Staging]
    G --> H[Core - Modelo normalizado]
    H --> I[Analytics - Data Warehouse]
    I --> J[Dashboard analitico]

    D -.-> K[Metadata y auditoria]
    F -.-> K

    L[GitHub Actions] -.-> D
    L -.-> F
```

CAMMESA constituye la fuente principal de información energética.

Georef proporciona información geográfica complementaria para la identificación y normalización de jurisdicciones argentinas.

Los componentes de extracción, validación, auditoría y carga en staging se encuentran implementados para el conjunto de datos de demanda horaria por provincia.

La integración de Georef, la capa core, el Data Warehouse, el dashboard y la infraestructura cloud corresponden a etapas posteriores del desarrollo.

### Arquitectura actualmente implementada

Estado de referencia: 11 de diciembre de 2026.

```mermaid
flowchart TD
    A[Excel CAMMESA] --> B[Bronze local]
    B --> C[Registro SHA-256]
    C --> D[Gestion de ejecuciones]
    D --> E[Extractor Python]
    E --> F[Validacion y Unpivot]
    F --> G[PostgreSQL COPY]
    G --> H[staging.hourly_demand]

    C -.-> I[metadata.source_files]
    D -.-> J[metadata.ingestion_runs]
```

La implementación actual permite procesar el archivo de demanda horaria por provincia desde su formato original hasta su almacenamiento validado en PostgreSQL.

Este pipeline constituye la implementación de referencia para incorporar nuevos conjuntos de datos.

## Principios de arquitectura

### Separación de responsabilidades

Cada componente debe tener una responsabilidad específica.

| Componente | Responsabilidad |
| --- | --- |
| File Registry | Identificar y registrar versiones de archivos |
| Run Manager | Administrar el ciclo de vida de las ejecuciones |
| Extractor | Obtener y transformar los datos de origen |
| Validación | Comprobar estructura, contenido y consistencia |
| Loader | Almacenar registros en PostgreSQL |
| Pipeline | Coordinar los componentes y las transacciones |
| Core | Integrar y normalizar datos del negocio |
| Data Warehouse | Preparar información para consultas analíticas |
| Dashboard | Presentar indicadores y visualizaciones |

Esta separación facilita el mantenimiento, la reutilización de código, las pruebas automatizadas y la incorporación de nuevos integrantes.

En la implementación actual, las reglas de validación específicas de cada dataset forman parte del extractor correspondiente.

### Idempotencia

La ejecución repetida de una misma operación no debe generar efectos adicionales no deseados sobre los datos.

EnergiaAR identifica las versiones de archivos mediante:

- Identificador del proveedor.
- Nombre del archivo.
- Hash SHA-256 de su contenido.

Si una versión de un archivo ya fue procesada exitosamente por el mismo pipeline, una nueva ejecución se registra como SKIPPED.

Si el contenido del archivo cambia, se registra una nueva versión y se permite su procesamiento.

La idempotencia actual evita cargas repetidas de una misma versión registrada.

La consolidación de observaciones provenientes de diferentes versiones será responsabilidad de la capa core.

Por lo tanto, la existencia de distintas versiones en staging no debe interpretarse automáticamente como un error de duplicación.

### Trazabilidad

Los registros almacenados deben poder relacionarse con los datos originales y con el proceso que los generó.

La arquitectura permite identificar:

- El proveedor de datos.
- El archivo de origen.
- La versión del archivo.
- Su hash SHA-256.
- La ejecución de ingesta.
- La fecha de procesamiento.
- El resultado de la ejecución.
- La cantidad de registros procesados.
- Los errores registrados.
- La fila del archivo original, cuando corresponda.

Esta información facilita auditorías, investigaciones de errores y reproducción de resultados.

### Reproducibilidad

El entorno de desarrollo utiliza:

- Python 3.12.
- uv para gestionar dependencias.
- uv.lock para reproducir versiones de dependencias.
- Docker Compose para administrar PostgreSQL.
- Migraciones SQL versionadas.
- Variables de entorno.
- GitHub Actions para controles automatizados.

El objetivo es que los integrantes puedan ejecutar el proyecto bajo condiciones equivalentes sin depender de configuraciones manuales no documentadas.

### Integridad transaccional

Las operaciones de carga deben respetar los límites transaccionales definidos por el pipeline.

Si ocurre un error durante la extracción, validación o carga, los registros parciales de esa ejecución deben revertirse.

El estado de la ejecución fallida debe conservarse en metadata.

Los extractores y loaders no deben confirmar transacciones de manera independiente cuando su administración corresponde al pipeline.

### Simplicidad y evolución incremental

La incorporación de nuevas tecnologías deberá responder a necesidades concretas.

No se deberán agregar dependencias, servicios cloud o frameworks únicamente por aumentar la cantidad de tecnologías utilizadas.

Se priorizará una implementación funcional, mantenible y verificable antes de incorporar mecanismos de mayor complejidad.

## Organización de los datos

EnergiaAR adopta una organización conceptual por capas, inspirada en la arquitectura Medallion.

Las capas Bronze, Silver y Gold representan diferentes niveles de procesamiento y preparación de los datos.

Estas capas no requieren necesariamente sistemas de almacenamiento independientes.

### Bronze

Contiene los datos originales obtenidos de las fuentes externas.

Características:

- Conservación del contenido original.
- Sin transformaciones de negocio.
- Organización por proveedor y formato.
- Identificación de versiones mediante SHA-256.
- Posibilidad de reprocesamiento.
- Independencia respecto de transformaciones posteriores.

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

Actualmente los archivos originales se almacenan localmente.

Los archivos de datos no deberán incluirse automáticamente en el repositorio Git.

Su distribución entre integrantes se realizará mediante un mecanismo acordado por el equipo.

Amazon S3 constituye una alternativa prevista para centralizar los archivos originales durante la etapa cloud.

### Silver

Representa los datos validados, estandarizados y preparados para su integración.

En EnergiaAR, estas responsabilidades se distribuyen entre los procesos Python, staging y la futura capa core.

Incluye operaciones como:

- Validación de estructuras.
- Conversión de tipos de datos.
- Transformación de formatos.
- Validación de fechas.
- Estandarización de unidades.
- Identificación de duplicados.
- Normalización de identificadores.
- Resolución de relaciones entre entidades.

No es obligatorio generar archivos físicos en data/silver para todos los pipelines.

### Gold

Representa los datos preparados para el consumo analítico.

Sus responsabilidades previstas incluyen:

- Modelos dimensionales.
- Indicadores energéticos.
- Agregaciones temporales.
- Comparaciones geográficas.
- Consultas analíticas.
- Información preparada para dashboards.

En EnergiaAR, esta capa estará representada principalmente por el Data Warehouse y las estructuras analíticas de PostgreSQL.

No es obligatorio generar archivos físicos en data/gold.

## Arquitectura de PostgreSQL

PostgreSQL constituye el motor de almacenamiento relacional y analítico del proyecto.

La separación de responsabilidades se realiza mediante schemas.

| Schema | Responsabilidad | Estado |
| --- | --- | --- |
| metadata | Registro y auditoría | Implementado |
| staging | Almacenamiento intermedio | Implementado para demanda horaria |
| core | Modelo relacional normalizado | Implementación inicial |
| analytics | Data Warehouse y estructuras analíticas | Pendiente de modelado |

Los schemas fueron establecidos mediante migraciones SQL.

### Metadata

Responsable del registro de proveedores, archivos y ejecuciones.

Tablas implementadas:

| Tabla | Responsabilidad |
| --- | --- |
| metadata.data_sources | Catálogo de proveedores de datos |
| metadata.source_files | Registro y versionado de archivos |
| metadata.ingestion_runs | Historial y auditoría de ejecuciones |

Relaciones principales:

```mermaid
erDiagram
    DATA_SOURCES ||--o{ SOURCE_FILES : provides
    SOURCE_FILES ||--o{ INGESTION_RUNS : processed_by
    INGESTION_RUNS ||--o{ HOURLY_DEMAND : generates
```

Las tablas de metadata son compartidas por los diferentes pipelines.

Los pipelines de nuevos datasets reutilizan estas estructuras compartidas.

#### Registro de proveedores

La tabla metadata.data_sources identifica los organismos o servicios que proporcionan datos.

Los proveedores deberán registrarse de manera centralizada para evitar inconsistencias.

#### Registro de archivos

La tabla metadata.source_files conserva información como:

- Proveedor.
- Nombre del archivo.
- Ubicación del archivo.
- Hash SHA-256.
- Tamaño.
- Fecha de registro.

#### Registro de ejecuciones

La tabla metadata.ingestion_runs conserva información como:

- Archivo procesado.
- Nombre del pipeline.
- Estado de ejecución.
- Fecha de inicio.
- Fecha de finalización.
- Registros leídos.
- Registros cargados.
- Registros rechazados.
- Mensaje de error.

Estados disponibles:

| Estado | Descripción |
| --- | --- |
| RUNNING | Ejecución iniciada |
| SUCCESS | Ejecución completada correctamente |
| FAILED | Ejecución finalizada con errores |
| SKIPPED | Procesamiento omitido |

### Staging

Responsable del almacenamiento de registros extraídos y validados.

Características:

- Conserva información relevante del origen.
- Permite identificar la ejecución de ingesta.
- Aplica restricciones de integridad.
- Facilita validaciones posteriores.
- Permite conservar diferentes versiones de los datos.
- Evita duplicados dentro de una misma ejecución mediante restricciones específicas del dataset.

Tabla actualmente implementada:

`staging.hourly_demand`

Campos principales:

| Campo | Descripción |
| --- | --- |
| staging_id | Identificador del registro |
| run_id | Identificador de la ejecución |
| source_row_number | Número de fila original del Excel |
| reporting_date | Fecha informada |
| reporting_hour | Hora informada por CAMMESA |
| province_name | Nombre provincial original |
| demand_mwh | Medición de demanda eléctrica en MWh |
| loaded_at | Fecha de carga del registro |

Cada nuevo dataset deberá contar con una estructura de staging adecuada a sus características.

No todos los conjuntos de datos deben utilizar las mismas columnas, restricciones o claves de negocio.

### Core

Responsable de consolidar los datos en un modelo relacional normalizado.

Sus responsabilidades previstas incluyen:

- Identificación de entidades del negocio.
- Normalización de datos.
- Estandarización de identificadores.
- Resolución de relaciones.
- Integración de catálogos oficiales.
- Consolidación de versiones.
- Eliminación de duplicados de negocio.
- Aplicación de integridad referencial.

La estructura inicial incluye el catálogo provincial mediante la tabla `core.provinces`.

La población efectiva del catálogo con información de Georef y la integración con los registros energéticos se encuentran pendientes.

#### Integración geográfica

El archivo de demanda horaria contiene información correspondiente a 22 columnas provinciales.

Georef proporciona un catálogo de 24 jurisdicciones argentinas.

Estas cantidades representan diferentes coberturas y no deben interpretarse como una inconsistencia automática.

La integración deberá contemplar:

- Diferencias en nombres.
- Abreviaturas.
- Acentos.
- Identificadores oficiales.
- Cobertura territorial de cada dataset.
- Posibles agrupaciones geográficas.

Por ejemplo:

| CAMMESA | Georef |
| --- | --- |
| CORRIENTES | Corrientes |
| CORDOBA | Córdoba |
| ENTRE RIOS | Entre Ríos |
| SGO.DEL ESTERO | Santiago del Estero |

La correspondencia definitiva deberá establecerse mediante reglas de mapeo explícitas.

No se deberán inventar observaciones para las jurisdicciones ausentes ni interpretar la falta de datos como demanda igual a cero.

También deberá verificarse el alcance geográfico de las categorías energéticas antes de asociarlas definitivamente con identificadores oficiales.

### Analytics — Data Warehouse

Responsable de preparar información para consultas analíticas y generación de indicadores.

Se implementará un modelo dimensional dentro del schema analytics.

Entidades candidatas:

- Dimensión de fecha.
- Dimensión de hora.
- Dimensión geográfica.
- Tabla de hechos de demanda eléctrica.

Modelo conceptual:

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_HOURLY_DEMAND : describes
    DIM_HOUR ||--o{ FACT_HOURLY_DEMAND : describes
    DIM_GEOGRAPHY ||--o{ FACT_HOURLY_DEMAND : describes
```

Este diagrama representa una propuesta conceptual y no una estructura actualmente implementada.

El diseño definitivo deberá establecer:

- Granularidad de los hechos.
- Dimensiones.
- Medidas.
- Claves primarias.
- Claves foráneas.
- Estrategias de actualización.
- Reglas de agregación.
- Tratamiento de versiones históricas.

El Data Warehouse deberá evitar contabilizar múltiples versiones de una misma observación de negocio.

## Arquitectura del pipeline de ingesta

El pipeline de demanda horaria de CAMMESA constituye la implementación de referencia para futuros datasets.

```mermaid
flowchart TD
    A[Archivo original] --> B[Calcular SHA-256]
    B --> C[Registrar archivo]
    C --> D[Adquirir advisory lock]
    D --> E{Version procesada exitosamente}

    E -->|Si| F[Registrar SKIPPED]
    E -->|No| G[Registrar RUNNING]

    G --> H[Confirmar inicio de ejecucion]
    H --> I[Extraer registros]
    I --> J[Validar y transformar]
    J --> K[Cargar mediante COPY]

    K -->|Exito| L[Registrar SUCCESS]
    L --> M[Commit]

    I -->|Error| N[Rollback]
    J -->|Error| N
    K -->|Error| N

    N --> O[Registrar FAILED]
    O --> P[Commit de auditoria]
```

### File Registry

Módulo:

[src/energia_ar/ingestion/file_registry.py](../src/energia_ar/ingestion/file_registry.py)

Responsabilidades:

- Calcular el hash SHA-256.
- Identificar archivos previamente registrados.
- Registrar nuevas versiones.
- Conservar información del archivo.
- Relacionar archivos con sus proveedores.

Funciones principales:

- calculate_sha256()
- register_source_file()

Este componente es reutilizable por los diferentes pipelines.

### Run Manager

Módulo:

[src/energia_ar/ingestion/run_manager.py](../src/energia_ar/ingestion/run_manager.py)

Responsabilidades:

- Consultar ejecuciones exitosas.
- Registrar el inicio de una ingesta.
- Registrar ejecuciones exitosas.
- Registrar ejecuciones fallidas.
- Registrar ejecuciones omitidas.
- Almacenar métricas de procesamiento.

Funciones principales:

- has_successful_run()
- start_ingestion_run()
- complete_ingestion_run()
- fail_ingestion_run()
- skip_ingestion_run()

El componente controla las transiciones de estado y evita modificar mediante sus funciones ejecuciones que ya finalizaron.

Este componente también es reutilizable por nuevos pipelines.

### Extractor

Módulo de referencia:

[src/energia_ar/ingestion/cammesa/hourly_demand.py](../src/energia_ar/ingestion/cammesa/hourly_demand.py)

Responsabilidades:

- Abrir el archivo Excel.
- Validar la existencia de la hoja requerida.
- Validar los encabezados.
- Validar columnas adicionales.
- Interpretar fechas y horas.
- Convertir valores numéricos.
- Detectar claves temporales duplicadas.
- Validar valores de demanda.
- Verificar la consistencia de los totales.
- Transformar columnas provinciales en registros individuales.

El extractor utiliza openpyxl en modo de solo lectura.

También utiliza generadores de Python para entregar los registros progresivamente sin almacenar todas las observaciones transformadas simultáneamente en memoria.

Cada nuevo dataset deberá definir sus propias reglas de extracción y validación.

### Loader

Módulo de referencia:

[src/energia_ar/ingestion/cammesa/hourly_demand_loader.py](../src/energia_ar/ingestion/cammesa/hourly_demand_loader.py)

Responsabilidades:

- Recibir registros previamente validados.
- Asociar registros con una ejecución.
- Realizar cargas masivas mediante PostgreSQL COPY.
- Informar la cantidad de registros cargados.

El loader recibe un iterable de registros, lo que permite trabajar con listas o generadores.

La administración de la transacción corresponde al pipeline.

El mecanismo de carga deberá adaptarse cuando las características de un nuevo dataset lo requieran.

### Pipeline

Módulo de referencia:

[src/energia_ar/ingestion/cammesa/hourly_demand_pipeline.py](../src/energia_ar/ingestion/cammesa/hourly_demand_pipeline.py)

Responsabilidades:

- Coordinar los componentes de ingesta.
- Registrar el archivo.
- Verificar ejecuciones exitosas anteriores.
- Administrar el ciclo de vida de la ejecución.
- Ejecutar la extracción.
- Ejecutar la validación y transformación.
- Ejecutar la carga.
- Administrar transacciones.
- Registrar resultados y errores.

El pipeline utiliza un advisory lock de PostgreSQL asociado al identificador del archivo registrado.

Este mecanismo busca evitar que dos ejecuciones que respeten el mismo protocolo de bloqueo procesen simultáneamente una misma versión registrada.

La idempotencia con datos reales fue verificada mediante ejecuciones secuenciales.

Las pruebas específicas de concurrencia quedan pendientes.

Actualmente la coordinación del pipeline se realiza mediante Python.

La incorporación de herramientas externas como Apache Airflow se evaluará posteriormente para programar y automatizar las ejecuciones.

## Estrategia de procesamiento de datos

### Extracción progresiva

Los archivos Excel pueden contener grandes cantidades de registros.

Para reducir el consumo de memoria, el extractor utiliza:

- openpyxl en modo read_only.
- Iteradores.
- Generadores.
- Modelos de datos inmutables.
- Procesamiento progresivo por fila.

Esta estrategia evita construir una lista con todas las observaciones transformadas.

Algunas estructuras auxiliares, como las claves utilizadas para detectar duplicados, permanecen en memoria durante la ejecución.

Por este motivo, el consumo de memoria no es estrictamente constante.

### Transformación Unpivot

El archivo de demanda horaria utiliza un formato ancho, donde cada provincia ocupa una columna diferente.

Ejemplo ilustrativo:

| Fecha | Hora | Corrientes | Chaco |
| --- | ---: | ---: | ---: |
| 2023-01-01 | 1 | 320 | 410 |

La transformación genera un formato largo:

| Fecha | Hora | Provincia | Demanda MWh |
| --- | ---: | --- | ---: |
| 2023-01-01 | 1 | CORRIENTES | 320 |
| 2023-01-01 | 1 | CHACO | 410 |

Los valores anteriores son exclusivamente ilustrativos.

Esta operación permite representar las observaciones provinciales mediante registros independientes.

En el archivo real:

- Filas horarias originales: 33.600.
- Columnas provinciales: 22.
- Registros transformados: 739.200.

La columna TOTAL se utiliza para verificar consistencia y no se almacena como una provincia adicional.

### Precisión numérica

Los valores de demanda se representan mediante Decimal en Python y NUMERIC en PostgreSQL.

Esta decisión busca preservar los valores numéricos leídos desde el archivo original y evitar introducir errores adicionales de aritmética binaria.

No se aplican redondeos arbitrarios durante la carga en staging.

La política de precisión de negocio deberá establecerse durante el diseño de core y analytics.

### Convención temporal

CAMMESA utiliza horas de reporte comprendidas entre 1 y 24 en el dataset de demanda horaria.

Esta convención se conserva en staging.

La representación definitiva de intervalos horarios y marcas temporales deberá establecerse durante el diseño de core y del Data Warehouse.

No se deberá convertir automáticamente la hora 24 en hora 0 de la misma fecha sin confirmar la interpretación temporal correspondiente.

### Granularidad

La granularidad define qué representa exactamente cada registro.

En staging.hourly_demand, cada registro representa una observación de demanda eléctrica correspondiente a:

- Una ejecución de ingesta.
- Una fecha de reporte.
- Una hora de reporte.
- Una provincia informada por CAMMESA.

La clave de negocio definitiva se establecerá en core, independientemente de las distintas ejecuciones de ingesta.

### Validación de calidad

Cada extractor deberá establecer controles de calidad adecuados al dataset.

Entre los controles implementados para demanda horaria se encuentran:

- Validación de estructura.
- Validación de encabezados.
- Validación de fechas.
- Validación del rango horario.
- Detección de duplicados.
- Validación de valores numéricos.
- Rechazo de valores negativos.
- Rechazo de valores no finitos.
- Verificación de consistencia de totales.

La tolerancia utilizada para comparar el total informado con la suma provincial es de 0,01 MWh.

La detección sistemática de períodos faltantes en futuras versiones del dataset queda pendiente de implementación.

### Estrategia ante errores

La implementación actual utiliza una estrategia fail-fast.

Si se detecta una inconsistencia que impide garantizar la calidad de los datos, el procesamiento se interrumpe.

La carga parcial se revierte y la ejecución se registra como FAILED.

Actualmente no se implementa una cuarentena independiente de registros rechazados.

La incorporación de mecanismos de procesamiento parcial deberá evaluarse según las necesidades de cada dataset.

### Interpretación de métricas

Las métricas del pipeline de demanda horaria se interpretan de la siguiente manera:

| Métrica | Interpretación |
| --- | --- |
| rows_read | Observaciones provinciales validadas y emitidas por el extractor |
| rows_loaded | Observaciones escritas y confirmadas en la carga exitosa |
| rows_rejected | Registros contabilizados como rechazados |
| started_at | Inicio registrado de la ejecución |
| finished_at | Finalización registrada de la ejecución |

En el pipeline actual, rows_read no representa la cantidad de filas físicas del Excel.

Debido a la transformación Unpivot, una fila original puede generar múltiples observaciones.

La estrategia fail-fast actual no contabiliza individualmente todos los registros inválidos. Por este motivo, rows_rejected puede permanecer en cero incluso cuando una ejecución falla por una validación.

El error correspondiente queda registrado en error_message.

## Estrategia de adquisición de datos geográficos

Georef constituye un servicio externo cuya disponibilidad no está controlada por EnergiaAR.

Durante el desarrollo se observaron interrupciones y tiempos de espera en las consultas al servicio.

Para reducir la dependencia de su disponibilidad, se conservó una copia local del catálogo de provincias.

La estrategia objetivo contempla:

```mermaid
flowchart TD
    A[Consultar Georef API] --> B{Respuesta valida}

    B -->|Si| C[Guardar snapshot en Bronze]
    B -->|No| D{Existe snapshot valido}

    D -->|Si| E[Utilizar snapshot local]
    D -->|No| F[Registrar error]

    C --> G[Validar catalogo]
    E --> G

    G --> H[Registrar archivo y version]
    H --> I[Integrar con PostgreSQL]
```

La implementación deberá contemplar:

- Tiempo máximo de espera.
- Validación de respuestas.
- Conservación de snapshots.
- Identificación de versiones.
- Validación de códigos únicos.
- Registro de errores.
- Utilización del último respaldo válido.
- Registro del origen y antigüedad del respaldo utilizado.

Un fallo de descarga no deberá sobrescribir una copia local previamente validada.

Actualmente se encuentra disponible el respaldo local en JSON.

La automatización de este flujo se encuentra pendiente.

## Migraciones de base de datos

Las estructuras de PostgreSQL se administran mediante archivos SQL versionados.

Actualmente se dispone de cinco migraciones correspondientes a:

- Creación de schemas.
- Creación de metadata.
- Registro inicial de proveedores.
- Creación del catálogo provincial.
- Creación de staging para demanda horaria.

Las migraciones deberán mantener un orden de ejecución explícito.

Cuando diferentes integrantes necesiten incorporar nuevas migraciones, deberán coordinar su numeración para evitar conflictos.

Las migraciones ya integradas a main no deberán modificarse de manera arbitraria.

Los cambios posteriores sobre estructuras existentes deberán realizarse mediante nuevas migraciones.

Actualmente GitHub Actions ejecuta los archivos SQL en orden sobre una instancia temporal de PostgreSQL antes de realizar las pruebas de integración.

Todavía no se dispone de un gestor de migraciones que registre automáticamente versiones aplicadas y checksums en bases de datos persistentes.

Esta funcionalidad podrá incorporarse posteriormente.

## Infraestructura local

EnergiaAR utiliza Docker Compose para administrar PostgreSQL.

Características implementadas:

- PostgreSQL 17.12.
- Persistencia mediante volumen Docker.
- Health checks.
- Variables de entorno.
- Puerto expuesto únicamente en localhost.
- Configuración UTC en el contenedor.
- Reinicio automático según la configuración de Docker.

Archivo de configuración:

[compose.yaml](../compose.yaml)

La conexión desde Python utiliza Psycopg 3.

Las credenciales reales se almacenan en el archivo local .env, que no deberá incluirse en Git.

El archivo .env.example proporciona una plantilla de configuración.

Cada integrante podrá utilizar su propia instancia local de PostgreSQL.

No es necesario disponer de infraestructura cloud compartida para comenzar a desarrollar nuevos pipelines.

Las instrucciones completas se encuentran en la [guía de instalación](getting-started.md).

## Infraestructura cloud

La integración con AWS se encuentra planificada.

Una alternativa para el MVP consiste en utilizar Amazon S3 como almacenamiento centralizado de archivos originales.

```mermaid
flowchart TD
    A[CAMMESA] --> C[Amazon S3 - Propuesto]
    B[Georef] --> C

    C --> D[Procesamiento Python]
    D --> E[PostgreSQL]
    E --> F[Data Warehouse]
    F --> G[Dashboard]
```

Este diagrama representa una arquitectura candidata y no infraestructura actualmente desplegada.

La ubicación definitiva del procesamiento, PostgreSQL y las herramientas de visualización deberá establecerse según las necesidades del MVP.

La selección de servicios dependerá de:

- Requisitos técnicos.
- Disponibilidad de recursos.
- Facilidad de despliegue.
- Seguridad.
- Costos.
- Beneficios gratuitos disponibles.
- Tiempo de implementación.

### Control de costos

Antes de aprovisionar recursos en AWS será obligatorio:

- Configurar AWS Budgets.
- Configurar Zero-Spend Budget.
- Verificar las alertas de facturación.
- Evaluar los costos de los servicios seleccionados.
- Verificar los beneficios disponibles en la cuenta.
- Eliminar recursos innecesarios.

Cuando esté disponible, se deberá configurar una alerta adicional de gastos proyectados.

Las alertas de presupuesto no constituyen un mecanismo automático de bloqueo de gastos.

### Seguridad cloud

La infraestructura deberá contemplar:

- Principio de mínimo privilegio.
- Permisos individuales.
- Protección de credenciales.
- Almacenamiento privado por defecto.
- Ausencia de secretos en el repositorio.
- Control de acceso a los recursos.
- Revisión de configuraciones antes del despliegue.

No se deberán compartir credenciales administrativas entre integrantes.

## Limitaciones actuales y evolución técnica

La arquitectura actual establece una base funcional para incorporar nuevos datasets.

Sin embargo, todavía existen componentes y mejoras pendientes.

Entre ellos:

- Adquisición automatizada de archivos.
- Integración automatizada de Georef.
- Consolidación de versiones en core.
- Validación de continuidad temporal.
- Definición definitiva de intervalos horarios.
- Pruebas específicas de concurrencia.
- Recuperación de ejecuciones abandonadas en estado RUNNING.
- Política de precisión numérica de negocio.
- Cuarentena de registros inválidos.
- Gestión avanzada de migraciones.
- Actualizaciones incrementales.
- Programación automática de pipelines.
- Monitoreo centralizado.
- Modelo dimensional.
- Data Warehouse.
- Dashboard.
- Infraestructura cloud.

Actualmente, los archivos originales deberán permanecer sin modificaciones durante su procesamiento para mantener la correspondencia entre su contenido y el hash registrado.

Estas limitaciones no invalidan la implementación existente.

Su resolución se priorizará según las necesidades funcionales, el alcance del MVP y la evolución del proyecto.

## Integración y evolución

Los pipelines de datasets pueden desarrollarse de forma independiente hasta Staging y reutilizan File Registry y Run Manager. Cristian Mansilla coordina la integración geográfica con Georef, la normalización de Core y el modelo analítico. Las asignaciones individuales de otros datasets aún no están confirmadas. La [guía de ingesta](ingestion-guide.md) contiene el procedimiento de implementación; el [flujo de desarrollo](development-workflow.md) define migraciones, ramas y revisiones.
