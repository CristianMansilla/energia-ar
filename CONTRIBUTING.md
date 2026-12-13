# Contribuir a EnergiaAR

EnergiaAR es un proyecto de equipo del Bootcamp Data & Cloud de Devlights. Esta guía reúne las reglas de incorporación; los procedimientos detallados están en el [flujo de desarrollo](docs/development-workflow.md) y la [guía de ingesta](docs/ingestion-guide.md).

## Comenzar

1. Leer el [README](README.md) y la [visión del MVP](docs/project-overview.md).
2. Configurar el entorno con la [guía de instalación](docs/getting-started.md).
3. Consultar la [arquitectura](docs/architecture.md) y el [catálogo de datasets](docs/data-sources.md) según la tarea.
4. Acordar alcance, criterios de aceptación y responsable antes de comenzar. El MVP distribuye trabajo entre Core, Analytics, Metabase/AWS y entrega; verificar el estado actual antes de tomar un archivo de otra persona.

El equipo organiza el trabajo en ramas por tarea. Los pipelines de nuevos datasets reutilizan el registro de archivos, la auditoría y las convenciones existentes. Cristian coordina la integración hacia Core y el flujo final; Agustina tiene asignados la carga de Analytics y el dashboard, y Fiorella el despliegue. Las responsabilidades acordadas no prueban que esas etapas estén completas. Los cambios sobre schemas, migraciones o componentes compartidos requieren coordinación previa.

## Proceso de contribución

1. Tomar una tarea acordada y actualizar la rama de trabajo según el [flujo de Git](docs/development-workflow.md).
2. Implementar el cambio con pruebas y documentación proporcionadas a su alcance. Para un dataset, seguir la [guía de ingesta](docs/ingestion-guide.md) desde el Data Profiling hasta la validación con datos reales.
3. Ejecutar los controles correspondientes y revisar el diff. Documentar resultados observados y limitaciones sin atribuir verificaciones no realizadas.
4. Abrir un Pull Request con alcance, cambios, pruebas, resultados y riesgos. La revisión y CI deben completarse antes de incorporar el cambio a `main`.

El [flujo de desarrollo](docs/development-workflow.md) define ramas, Conventional Commits, migraciones, dependencias, conflictos, Pull Requests y protección de `main`.

## Estándares mínimos

- Código, nombres de archivos, ramas, commits y títulos de Pull Requests en inglés; documentación técnica en español.
- Python 3.12, tipado estricto, Ruff, Mypy y Pytest según [`pyproject.toml`](pyproject.toml).
- Migraciones SQL versionadas y numeración coordinada; no alterar arbitrariamente migraciones ya integradas.
- Componentes pequeños, responsabilidades claras y reutilización de las interfaces compartidas.
- Para ingestas: contrato de datos, granularidad y unidades explícitas; validación, trazabilidad, idempotencia e integridad transaccional.
- Consultar el [perfilado de referencia](docs/data-profiling/hourly-demand-by-province.md) como ejemplo de resultados observados.

Los comandos de calidad y los criterios de revisión están en el [flujo de desarrollo](docs/development-workflow.md#controles-de-calidad). La [guía de ingesta](docs/ingestion-guide.md#definición-de-terminado) incluye los criterios específicos para pipelines.

## Seguridad y uso de datos

No versionar `.env`, contraseñas, tokens, claves privadas, credenciales AWS, archivos Excel originales ni datos sin autorización de publicación. Antes de redistribuir datos o derivados, verificar las condiciones de cada fuente. Si se expone una credencial, informar el incidente y revocarla o rotarla; eliminarla en un commit posterior no borra su historial.

Antes de aprovisionar AWS se configuran los controles de presupuesto previstos, incluido Zero-Spend Budget y alertas de gastos proyectados cuando corresponda. Las alertas no bloquean automáticamente los gastos.

## Uso de inteligencia artificial

El uso de herramientas de IA como asistencia está sujeto a las normas académicas aplicables. Cada integrante comprende y revisa lo que incorpora, verifica el resultado con pruebas y datos cuando corresponda, y puede justificar sus decisiones. No compartir secretos con estas herramientas ni presentar código, contribuciones o resultados inventados.

## Comunicación

Compartir tarea, avances, resultados, bloqueos y decisiones que afecten a otros integrantes. Las dudas sobre unidades, granularidad o reglas de negocio se resuelven antes de codificar supuestos. Las responsabilidades específicas se coordinan dentro del equipo.
