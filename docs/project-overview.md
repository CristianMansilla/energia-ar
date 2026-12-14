# EnergiaAR — Visión general

EnergiaAR es el proyecto final del Bootcamp 5.0 Data & Cloud de Devlights. Busca convertir la demanda eléctrica horaria de CAMMESA en información trazable para análisis, integrada con el catálogo oficial de jurisdicciones de Georef. El despliegue y el dashboard horario del MVP se verificaron el **14 de diciembre de 2026**; la revisión funcional detectó [hallazgos pendientes](validation/aws-deployment-validation.md#hallazgos-pendientes-de-corrección).

## Problema y objetivos

El archivo CAMMESA organiza una hora por fila y 22 series provinciales por columnas. Su consulta directa dificulta comparar períodos y jurisdicciones, conciliar totales y rastrear qué versión originó cada resultado. Los nombres de CAMMESA requieren equivalencias explícitas con los códigos oficiales de Georef.

El objetivo general es un flujo reproducible desde los archivos originales hasta un modelo transaccional normalizado, un esquema estrella, indicadores en Metabase y despliegue AWS. Los objetivos específicos son: validar calidad y unidades, auditar archivos y ejecuciones, evitar cargas duplicadas, conservar linaje, ofrecer consultas analíticas y documentar la instalación y defensa técnica.

## Alcance del MVP

La entrega mínima se concentra en un Excel de demanda horaria por provincia y un JSON Georef. Incluye ingesta, Metadata, Staging, Core, Analytics, dashboard de cuatro pestañas y nueve visualizaciones, despliegue en EC2 y acceso de evaluación. No exige incorporar los otros 22 Excel de CAMMESA.

Las preguntas de negocio cubren demanda total, hora pico, promedio diario, evolución mensual, perfil horario, ranking y participación provincial, comparación entre semana y fin de semana, y una matriz de día y hora. Los filtros previstos son año, mes y provincia. La comparación de 2026 debe reconocer que el archivo termina en octubre. El dashboard [Demanda eléctrica por provincia](https://energia-ar.duckdns.org/dashboard/2-demanda-electrica-por-provincia) se publicó en la colección compartida EnergiaAR con cuatro pestañas y nueve visualizaciones basadas en la demanda horaria provincial. Las agregaciones mensuales de algunas tarjetas no corresponden al dataset independiente de Balance Mensual. La validación manual detectó fallos en el KPI Hora pico, filtros y presentación; ver [evidencia AWS](validation/aws-deployment-validation.md#validación-funcional-del-dashboard).

La arquitectura desplegada utiliza PostgreSQL para Metadata, Staging, Core y Analytics; Metabase consulta Analytics con un usuario de solo lectura y conserva sus usuarios y dashboards en una base propia. La [arquitectura técnica](architecture.md) distingue los modelos desplegados de las mejoras futuras.

## Estado al 14 de diciembre de 2026

La ingesta CAMMESA y Georef, las 22 equivalencias y la normalización hacia Core están implementadas y fueron validadas con datos reales. Una validación histórica desde una base temporal vacía cargó 24 jurisdicciones y 739.200 observaciones Core; una segunda ejecución omitió las ingestas y evitó escrituras Core. Los tiempos locales fueron 32,22 s y 6,55 s. Las migraciones 0001–0008 se aplicaron en esa validación; la base temporal luego se eliminó y la base principal se conservó.

Las migraciones 0008–0010 implementan los modelos Analytics horario y mensual. La [carga y conciliación horaria](../sql/analytics/load_star_schema.sql) y el [pipeline mensual](monthly-balance-pipeline.md) están publicados; el comando principal sigue terminando en Core horario. El [smoke test local](validation/infrastructure-smoke-test.md) comprobó ambos modelos y una visualización de prueba en Metabase. El despliegue EC2, HTTPS, el dashboard horario y el acceso de Profesores están verificados. Las cuatro pestañas y nueve preguntas fueron visibles; los filtros de KPIs, Tendencias y Ranking cambiaron resultados, mientras Segmentación carecía de filtros globales. La [validación AWS](validation/aws-deployment-validation.md) registra los hallazgos sin declararlos resueltos.

La validación de código anterior a esta actualización documental registró 285 pruebas aprobadas sin omisiones locales y 95,81 % de cobertura del paquete `energia_ar`, incluidas ramas. [CI](technical-debt.md) aún omite las pruebas mensuales de integración; estas cifras no corresponden a una ejecución nueva durante la redacción.

## Equipo y responsabilidades

El equipo actual es de cuatro personas: Cristian Mansilla, Agustina Aylen Solis, Ana Fiorella Arduino de Michielis y Milo Tahiel Rodriguez Antorena. Cristian lidera y coordina técnicamente. Las responsabilidades originales se registraron en la división de tareas; los commits verificables y las actividades pendientes se distinguen en el [README](../README.md#equipo). Una asignación original no demuestra autoría de una implementación ni la finalización de un checkpoint externo.

## Límites y ampliaciones

El MVP requiere corregir y volver a validar los hallazgos funcionales y de presentación del dashboard de Metabase. La población y conciliación de Analytics se validaron localmente y en AWS; el acceso HTTPS de una cuenta temporal de Profesores también se comprobó. Crew Control, el video y la entrega final requieren verificación fuera de Git. El cronograma original de viernes a lunes es una planificación; sus hitos no se dan por completados por la sola integración de Pull Requests.

Generación, precios, intercambios, clima, actualizaciones programadas, Airflow, S3, mapas geográficos avanzados, dominio propio y monitoreo avanzado son posibles ampliaciones posteriores. Metabase ya se publica por HTTPS mediante Caddy; el smoke test del 13/12 fue local y tiene [evidencia separada](validation/infrastructure-smoke-test.md). Los archivos originales y secretos no se publican en Git. El Zero-Spend Budget y las alertas son controles de aviso, no límites automáticos de gasto.
