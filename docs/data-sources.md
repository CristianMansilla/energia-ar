# EnergiaAR — Fuentes y datasets

Este catálogo registra las fuentes, los 23 Excel disponibles y su prioridad documental al 11 de diciembre de 2026. Los tamaños describen archivos locales de referencia y pueden cambiar con nuevas publicaciones.

## Fuentes

| Fuente | Función | Estado |
| --- | --- | --- |
| CAMMESA | Información energética principal | 23 Excel disponibles; dos ingestas validadas |
| Georef | Catálogo geográfico oficial complementario | JSON disponible; 24 jurisdicciones integradas en Core |
| Open-Meteo | Información meteorológica complementaria | Ampliación posterior al MVP |

Los Excel provienen de **un mismo proveedor**, CAMMESA, aunque sus estructuras y granularidades son distintas. La API de CAMMESA fue explorada y sus PDF sirven como referencia; ningún pipeline de API o PDF forma parte de la implementación actual. El consumo automatizado de APIs se evalúa después del MVP. Georef no aporta mediciones energéticas.

## Inventario Excel de CAMMESA

La colección ocupa aproximadamente **43,90 MiB**. Los tamaños individuales se redondearon a dos decimales (1 MiB = 1.048.576 bytes). `VALIDADO` corresponde a la ingesta con datos reales; `DISPONIBLE` sólo confirma el archivo local, sin validar su contenido. Los ID `CAM-001` a `CAM-023` son identificadores documentales, no claves de PostgreSQL.

| ID | Archivo original | Tamaño (MiB) | Estado | Prioridad propuesta |
| --- | --- | ---: | --- | --- |
| CAM-001 | Demanda Horaria por Provincia.xlsx | 8,97 | VALIDADO | MVP |
| CAM-002 | Agentes MEM.xlsx | 0,43 | DISPONIBLE | MEDIA |
| CAM-003 | Balance Mensual.xlsx | 0,05 | VALIDADO | ALTA |
| CAM-004 | Caudales Diarios.xlsx | 0,30 | DISPONIBLE | BAJA |
| CAM-005 | Combustibles Diarios.xlsx | 0,12 | DISPONIBLE | MEDIA |
| CAM-006 | Combustibles Mensual.xlsx | 1,12 | DISPONIBLE | MEDIA |
| CAM-007 | Costo Marginal Operado.xlsx | 3,77 | DISPONIBLE | MEDIA |
| CAM-008 | Cotas Diarias.xlsx | 0,58 | DISPONIBLE | BAJA |
| CAM-009 | Demanda - Req Máx.xlsx | 2,25 | DISPONIBLE | ALTA |
| CAM-010 | Demanda Horaria por Tipo.xlsx | 2,35 | DISPONIBLE | ALTA |
| CAM-011 | Demanda Mensual.xlsx | 3,96 | DISPONIBLE | ALTA |
| CAM-012 | Disponibilidad Mensual.xlsx | 0,37 | DISPONIBLE | MEDIA |
| CAM-013 | Factor de carga EOyFV.xlsx | 0,68 | DISPONIBLE | MEDIA |
| CAM-014 | Factor de Emisión.xlsx | 1,69 | DISPONIBLE | MEDIA |
| CAM-015 | Generación Local Mensual.xlsx | 2,43 | DISPONIBLE | ALTA |
| CAM-016 | Hidro Binacional.xlsx | 0,07 | DISPONIBLE | MEDIA |
| CAM-017 | Import-Export Horaria.xlsx | 1,61 | DISPONIBLE | MEDIA |
| CAM-018 | Import-Export Mensual.xlsx | 0,04 | DISPONIBLE | ALTA |
| CAM-019 | Información Adicional.xlsx | 0,03 | DISPONIBLE | POR EVALUAR |
| CAM-020 | Oferta Total Horaria.xlsx | 6,22 | DISPONIBLE | ALTA |
| CAM-021 | Potencia Instalada.xlsx | 0,10 | DISPONIBLE | ALTA |
| CAM-022 | Precio Medio Estacional.xlsx | 6,74 | DISPONIBLE | MEDIA |
| CAM-023 | Precios Mensuales.xlsx | 0,02 | DISPONIBLE | MEDIA |

Las prioridades son propuestas; no obligan a procesar los 23 archivos para el MVP ni equivalen a asignaciones individuales. El equipo selecciona nuevas ingestas según relevancia, calidad, cobertura, costo de implementación y tiempo disponible. Los datasets de prioridad ALTA son candidatos, no compromisos de entrega.

### Demanda horaria por provincia (CAM-001)

El archivo `Demanda Horaria por Provincia.xlsx` es el dataset de referencia. El pipeline validado convierte 33.600 filas horarias y 22 series provinciales en 739.200 registros de Staging para el período 2023-01-01 a 2026-10-31. La hoja es `Demanda por Provincia`; la ruta local es `data/bronze/cammesa/excel/Demanda Horaria por Provincia.xlsx`.

El [Data Profiling](data-profiling/hourly-demand-by-province.md) conserva la estructura, los controles observados, las unidades y las decisiones de transformación. La [arquitectura](architecture.md) documenta el contrato de almacenamiento y la [guía de ingesta](ingestion-guide.md) el procedimiento para otros datasets.

### Balance Mensual (CAM-003)

El [perfilado](data-profiling/monthly-balance.md) y el [pipeline independiente](monthly-balance-pipeline.md) documentan el balance agregado mensual de CAMMESA, sus 11 componentes, dos totales y 46 meses. Ingesta, Core y Analytics mensual se validaron en una base aislada; las [consultas para Metabase](monthly-balance-dashboard-queries.sql) están preparadas, pero la pestaña todavía no está construida. Esta ampliación sigue siendo opcional y el archivo no contiene desglose provincial.

## Georef (GEO-001)

Georef proporciona los códigos y nombres oficiales de 24 jurisdicciones argentinas. El respaldo validado se encuentra en `data/bronze/georef/json/provincias.json`; tiene 24 identificadores únicos. El endpoint de referencia es `https://apis.datos.gob.ar/georef/api/provincias?campos=id,nombre&max=24&orden=id`. Los códigos se conservan como cadenas para no perder ceros iniciales.

Cristian Mansilla implementó la ingesta de Georef y la normalización de Core. El JSON validado cargó 24 jurisdicciones en `core.provinces`; `core.province_aliases` conserva 22 equivalencias con los nombres de CAMMESA. El dataset CAM-001 tiene 22 series, de modo que su cobertura no equivale al catálogo de 24 jurisdicciones. La ausencia de observaciones no representa demanda cero y no se generan registros artificiales. No se infiere la relación de Buenos Aires con CABA sin evidencia de la fuente.

Durante la exploración del servicio se observaron interrupciones. La descarga automatizada debe manejar tiempos de espera, errores HTTP, validación de respuestas y conservación del respaldo; un error no debe sobrescribir un archivo local válido. La descarga automatizada todavía no está implementada. [Referencia oficial de Georef](https://www.argentina.gob.ar/georef).

## Open-Meteo

Se considera para relacionar condiciones meteorológicas con demanda eléctrica después del MVP. Su uso, licencia, granularidad y cobertura deberán evaluarse antes de diseñar una ingesta. [Sitio oficial](https://open-meteo.com/).

## Conservación, versiones y actualización

Los archivos originales se conservan sin edición bajo `data/bronze/<fuente>/<formato>/` y fuera de Git. Una misma ejecución reproducible requiere la misma versión del archivo; el hash SHA-256 permite comprobarla. El equipo coordina el acceso al archivo necesario para cada tarea sin distribuir obligatoriamente toda la colección.

`metadata.source_files` identifica versiones por fuente, nombre y SHA-256; registra ruta, tamaño y fecha. `metadata.ingestion_runs` conserva el historial de ejecuciones. Los ID documentales de este catálogo son distintos de `source_id`, `file_id` y `run_id`. El registro del hash no sustituye la conservación de los bytes originales.

Una nueva versión puede cambiar datos ya publicados. El pipeline actual registra y procesa versiones distintas, y Core selecciona la última observación de cada provincia, fecha y hora por `finished_at`, `run_id` y `staging_id`, preservando las observaciones no reemplazadas. La descarga y planificación periódica siguen pendientes. Antes de publicar archivos o resultados derivados se verifican las condiciones de uso de cada fuente. Las credenciales y los datos cuya publicación no esté autorizada permanecen fuera del repositorio.

## Estados y responsabilidades

| Estado documental | Significado |
| --- | --- |
| PLANIFICADO | Fuente o dataset identificado para una posible incorporación |
| DISPONIBLE | Archivo o respuesta obtenido |
| PERFILADO | Estructura y calidad analizadas |
| EN DESARROLLO | Pipeline en implementación |
| IMPLEMENTADO | Pipeline desarrollado y probado |
| VALIDADO | Ejecución con datos reales comprobada |
| INTEGRADO | Incorporado a Core |
| ANALÍTICO | Disponible para análisis |
| BLOQUEADO | Dependencia o problema pendiente |

Estos estados no son los estados de ejecución `RUNNING`, `SUCCESS`, `FAILED` y `SKIPPED` de PostgreSQL. Cristian desarrolló el pipeline de referencia, Georef, Core y la orquestación. Agustina implementó la migración del esquema estrella y tiene asignada la carga de Analytics y el dashboard. Fiorella integró la configuración local de Metabase, el acceso de solo lectura y la guía de despliegue; AWS sigue sujeto a verificación. Las tareas originales de Milo sobre consultas y README no equivalen a autoría de los commits integrados, que Git atribuye a Fiorella.
