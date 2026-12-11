# EnergiaAR — Visión general del proyecto

EnergiaAR es un proyecto colaborativo de ingeniería de datos y analítica del mercado eléctrico argentino, desarrollado como trabajo final del Bootcamp Data & Cloud de Devlights. Su fecha objetivo de entrega del MVP es el 14 de diciembre de 2026.

## Contexto y problemática

CAMMESA publica información energética en archivos con estructuras y granularidades diferentes. Consultarlos y compararlos directamente exige validar formatos, calidad, cobertura y unidades; también dificulta reproducir las transformaciones y rastrear el origen de cada resultado. EnergiaAR organiza ese trabajo en un flujo trazable y reutilizable.

CAMMESA es la fuente energética principal. Georef aporta identificadores territoriales oficiales; Open-Meteo es una posible fuente meteorológica para después del MVP. El inventario y el estado de cada dataset se mantienen en [Fuentes de datos](data-sources.md).

## Objetivo y alcance del MVP

El objetivo es integrar, procesar, almacenar y analizar datos públicos del mercado eléctrico argentino mediante prácticas de ingeniería de datos, desarrollo de software colaborativo e infraestructura reproducible.

El MVP prioriza un flujo de extremo a extremo para la **demanda eléctrica horaria por provincia**, desde el archivo CAMMESA original hasta indicadores y visualizaciones. Contempla:

1. Conservar el archivo original, registrar su versión y auditar las ejecuciones.
2. Extraer, validar y cargar los datos en PostgreSQL sin duplicar una versión ya procesada.
3. Integrar el catálogo Georef y normalizar los registros en Core.
4. Construir el modelo analítico, los indicadores y un dashboard de demanda con exploración temporal y geográfica.
5. Integrar componentes cloud seleccionados, de acuerdo con las necesidades y recursos disponibles.
6. Entregar código, pruebas, documentación y una demostración reproducible.

Los 23 Excel disponibles de CAMMESA no tienen que estar incorporados para completar el MVP. Las decisiones de capas, schemas y transacciones se explican en [Arquitectura](architecture.md).

## Estado y resultado esperado

Al 11 de diciembre de 2026, la infraestructura local, las migraciones y el pipeline de demanda horaria hasta Staging están implementados. La ejecución con datos reales cargó 739.200 observaciones de 22 series provinciales correspondientes a 1.400 fechas entre 2023-01-01 y 2026-10-31. La repetición secuencial de la misma versión se omitió sin añadir registros. La medición de referencia registró 119 pruebas aprobadas y 98,70 % de cobertura Python; estos valores no se actualizan automáticamente.

El catálogo JSON de las 24 jurisdicciones Georef está disponible localmente y existe la tabla `core.provinces`, pero la ingesta del catálogo y la transformación hacia Core siguen pendientes. El Data Warehouse, los indicadores, el dashboard y la integración cloud también están pendientes del MVP. La protección automática de `main` aún no está configurada.

El resultado esperado es un recorrido reproducible desde el archivo original hasta consultas y visualizaciones validadas, con origen, versión y ejecuciones trazables. El [README](../README.md) resume el estado; la [arquitectura](architecture.md) detalla los límites técnicos.

## Equipo y estrategia

El equipo está formado por cinco integrantes. Cristian Mansilla lidera y coordina técnicamente el proyecto, y desarrolló su base técnica inicial. Actualmente se encarga de la integración geográfica mediante Georef, la normalización de Core y la coordinación del modelo analítico. Las asignaciones de datasets a los demás integrantes todavía no están confirmadas.

El desarrollo se organiza en tareas y pipelines independientes que reutilizan los componentes compartidos. La integración de Core, el Data Warehouse y las visualizaciones se coordina centralmente. La [guía de contribución](../CONTRIBUTING.md) y el [flujo de desarrollo](development-workflow.md) establecen las convenciones.

## Límites y ampliaciones

El MVP se concentra en el flujo de demanda provincial. La incorporación extensiva de otros datasets, la automatización de actualizaciones, las APIs de CAMMESA, la información meteorológica, la orquestación avanzada, los modelos predictivos y una API o portal de consulta son posibles ampliaciones posteriores. Ninguna tecnología prevista se considera implementada por figurar en el diseño.

Antes de utilizar AWS, el proyecto contempla controles de seguridad y costos mediante AWS Budgets, incluido Zero-Spend Budget y alertas de gastos proyectados cuando corresponda. Las alertas no bloquean automáticamente los gastos.
