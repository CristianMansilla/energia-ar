# EnergiaAR — Visión general

EnergiaAR es el proyecto final del Bootcamp 5.0 Data & Cloud de Devlights. Busca convertir la demanda eléctrica horaria de CAMMESA en información trazable para análisis, integrada con el catálogo oficial de jurisdicciones de Georef. La entrega del MVP está prevista para el **14 de diciembre de 2026**.

## Problema y objetivos

El archivo CAMMESA organiza una hora por fila y 22 series provinciales por columnas. Su consulta directa dificulta comparar períodos y jurisdicciones, conciliar totales y rastrear qué versión originó cada resultado. Los nombres de CAMMESA requieren equivalencias explícitas con los códigos oficiales de Georef.

El objetivo general es un flujo reproducible desde los archivos originales hasta un modelo transaccional normalizado, un esquema estrella, indicadores en Metabase y despliegue AWS. Los objetivos específicos son: validar calidad y unidades, auditar archivos y ejecuciones, evitar cargas duplicadas, conservar linaje, ofrecer consultas analíticas y documentar la instalación y defensa técnica.

## Alcance del MVP

La entrega mínima se concentra en un Excel de demanda horaria por provincia y un JSON Georef. Incluye ingesta, Metadata, Staging, Core, Analytics, dashboard de cuatro pestañas y nueve visualizaciones, despliegue en EC2 y acceso de evaluación. No exige incorporar los otros 22 Excel de CAMMESA. El informe académico también plantea relaciones N:N en el modelo transaccional; el [estado físico y la brecha detectada](architecture.md#requisitos-académicos-y-límites-del-modelo) se documentan sin dar ese requisito por cumplido.

Las preguntas de negocio cubren demanda total, hora pico, promedio diario, evolución mensual, perfil horario, ranking y participación provincial, comparación entre semana y fin de semana, y una matriz de día y hora. Los filtros previstos son año, mes y provincia. La comparación de 2026 debe reconocer que el archivo termina en octubre. Las [nueve consultas SQL](dashboard-queries.sql) son un insumo para construir el dashboard; su existencia no acredita visualizaciones publicadas.

La arquitectura objetivo utiliza PostgreSQL para Metadata, Staging, Core y Analytics; Metabase consulta Analytics con un usuario de solo lectura y conserva sus usuarios y dashboards en una base propia. La [arquitectura técnica](architecture.md) separa las estructuras implementadas del flujo pendiente.

## Estado al 13 de diciembre de 2026

La ingesta CAMMESA y Georef, las 22 equivalencias y la normalización hacia Core están implementadas y fueron validadas con datos reales. Una validación histórica desde una base temporal vacía cargó 24 jurisdicciones y 739.200 observaciones Core; una segunda ejecución omitió las ingestas y evitó escrituras Core. Los tiempos locales fueron 32,22 s y 6,55 s. Las migraciones 0001–0008 se aplicaron en esa validación; la base temporal luego se eliminó y la base principal se conservó.

La migración 0008 implementa las **tablas** del esquema estrella. En esta revisión no aparecen scripts de población o conciliación de Analytics; el comando principal termina en Core. Hay nueve consultas SQL para Metabase, pero el dashboard construido, el acceso externo y un despliegue EC2 no son verificables desde el repositorio. La guía de despliegue describe el procedimiento previsto, no un hecho consumado.

La medición proporcionada al 13 de diciembre registra 262 pruebas aprobadas y 99,29 % de cobertura del paquete `energia_ar`, incluidas ramas. Es evidencia histórica y se distingue de cualquier suite ejecutada durante esta auditoría.

## Equipo y responsabilidades

El equipo actual es de cuatro personas: Cristian Mansilla, Agustina Aylen Solis, Ana Fiorella Arduino de Michielis y Milo Tahiel Rodriguez Antorena. Cristian lidera y coordina técnicamente. Las responsabilidades originales se registraron en la división de tareas; los commits verificables y las actividades pendientes se distinguen en el [README](../README.md#equipo). Una asignación original no demuestra autoría de una implementación ni la finalización de un checkpoint externo.

## Límites y ampliaciones

El MVP requiere completar la población y validación de Analytics, configurar las nueve visualizaciones en Metabase, comprobar los filtros, el despliegue AWS y el acceso de los docentes. Crew Control, el video y la entrega final requieren verificación fuera de Git. El cronograma original de viernes a lunes es una planificación; sus hitos no se dan por completados por la sola integración de Pull Requests.

Generación, precios, intercambios, clima, actualizaciones programadas, Airflow, S3, mapas geográficos avanzados, dominio propio, HTTPS y monitoreo avanzado son posibles ampliaciones posteriores. Los archivos originales y secretos no se publican en Git. El Zero-Spend Budget y las alertas son controles de aviso, no límites automáticos de gasto.
