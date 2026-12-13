# CAMMESA — Demanda horaria por provincia

## 1. Dataset y archivo de referencia

| Atributo | Valor observado |
| --- | --- |
| Fuente energética | CAMMESA |
| Archivo | Demanda Horaria por Provincia.xlsx |
| Hoja | Demanda por Provincia |
| Capa de origen | Bronze |
| Formato | XLSX |
| Fila de encabezado | 4 |
| Filas declaradas | 33.604 |
| Columnas declaradas | 32 |
| Filas de datos válidas | 33.600 |
| Columnas con contenido | 31 |
| Series provinciales | 22 |
| Granularidad | Horaria |
| Período observado | 2023-01-01 a 2026-10-31 |
| Fechas distintas | 1.400 |

Estos valores describen la versión del archivo utilizada en el perfilado inicial; no son un contrato para todas las versiones futuras.

## 2. Estructura y calidad observada

Cada fila del archivo presenta una fecha y una hora, 22 valores provinciales y un total informado por CAMMESA. Ocho columnas contienen atributos temporales o de calendario.

| Control | Resultado |
| --- | ---: |
| Valores de demanda faltantes | 0 |
| Combinaciones fecha/hora duplicadas | 0 |
| Valores no numéricos | 0 |
| Valores negativos | 0 |
| Filas de datos inesperadas | 0 |
| Filas de datos vacías | 0 |
| Observaciones por hora | 1.400 |
| Columnas sin nombre | 1 |
| Valores no vacíos en columnas sin nombre | 0 |
| Totales comparados | 33.600 |
| Totales coincidentes | 33.600 |
| Totales discrepantes | 0 |
| Totales omitidos | 0 |
| Diferencia máxima observada | 0,0000000000 |

La comparación del total utiliza una tolerancia absoluta de 0,01. La columna AF figura en las dimensiones declaradas de la hoja, pero no contiene encabezado ni valores en el rango perfilado. El archivo original de Bronze se conserva sin modificaciones.

## 3. Transformación e ingesta implementadas

El Extractor transforma las 33.600 filas horarias en 739.200 observaciones provinciales mediante Unpivot. Cada registro contiene la fila física de origen, la fecha, la hora informada por CAMMESA, el nombre provincial original y la demanda en MWh. El total informado se usa para conciliación y no se carga como provincia.

El Extractor valida encabezados, fechas, horas de 1 a 24, valores numéricos finitos y no negativos, duplicados de fecha/hora y conciliación de totales. Ignora filas completamente vacías y rechaza valores adicionales inesperados. El Loader escribe los registros validados en `staging.hourly_demand` mediante PostgreSQL COPY. Una falla revierte la carga de esa ejecución; el estado FAILED se registra después del rollback.

La tabla de Staging conserva la hora de origen sin convertirla en timestamp. La semántica del intervalo horario requiere confirmación antes de esa conversión. La columna `demand_mwh` y su unidad MWh responden al contrato actual de ingesta; cualquier revisión de la unidad informada por CAMMESA requerirá revisar el contrato y el modelo.

## 4. Integración geográfica y Core

La ingesta de Georef incorpora 24 jurisdicciones oficiales. Las 22 equivalencias de CAMMESA se guardan en `core.province_aliases`; la transformación carga una observación por provincia canónica, fecha y hora en `core.hourly_demand`, con `staging_id` como linaje. En Staging, la unicidad se aplica por ejecución, fecha, hora y nombre provincial; Core selecciona la versión exitosa más reciente de cada observación. Esta integración fue validada con los datos de referencia al 13 de diciembre de 2026.

## 5. Reproducibilidad

Desde la raíz del proyecto, el perfilado se reproduce con:

`uv run --locked python scripts/profile_hourly_demand.py`

La ejecución requiere el archivo original en la ruta local documentada en [Fuentes de datos](../data-sources.md#demanda-horaria-por-provincia-cam-001). Los resultados numéricos anteriores corresponden al archivo perfilado inicialmente y deben comprobarse de nuevo si cambia su contenido.
