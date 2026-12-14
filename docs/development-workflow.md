# EnergiaAR — Flujo de desarrollo

El equipo utiliza ramas por tarea, Pull Requests, revisión de código e integración continua. Esta guía concentra las convenciones de Git y calidad; la [guía de ingesta](ingestion-guide.md) explica cómo implementar datasets y la [arquitectura](architecture.md) documenta las decisiones técnicas. La planificación del MVP asigna Core y orquestación a Cristian, Analytics y dashboard a Agustina, infraestructura y AWS a Fiorella, y coordinación de entrega a Milo. El estado de cada trabajo se comprueba en Git o con el equipo; las asignaciones no acreditan finalización.

## Estrategia de control de versiones

EnergiaAR utiliza Git como sistema de control de versiones
y GitHub como plataforma de colaboración.

El proyecto adopta un flujo de trabajo inspirado en GitHub Flow.

La estrategia consiste en mantener una rama principal estable
y utilizar ramas independientes para desarrollar cambios.

No se requiere una rama develop permanente.

```mermaid
flowchart TD
    A[main actualizada] --> B[Crear rama de trabajo]
    B --> C[Implementar cambios]
    C --> D[Ejecutar pruebas]
    D --> E[Crear commits]
    E --> F[Publicar rama]
    F --> G[Crear Pull Request]
    G --> H[GitHub Actions]
    H --> I{Controles aprobados}
    I -->|No| C
    I -->|Si| J[Revision de codigo]
    J --> K{Revision aprobada}
    K -->|No| C
    K -->|Si| L[Merge a main]
    L --> M[Eliminar rama]
    M --> N[Actualizar repositorio local]
```

Cada rama deberá representar una tarea o conjunto de cambios
claramente relacionados.

## Rama principal

La rama principal del proyecto es:

```text
main
```

Esta rama representa el estado integrado del proyecto.

Deberá contener cambios revisados, documentados y validados
mediante los controles correspondientes.

### Reglas de main

- No desarrollar funcionalidades directamente sobre main.
- No realizar commits directos como práctica habitual.
- No realizar force push.
- No eliminar la rama.
- No incorporar cambios que rompan funcionalidades existentes.
- No incorporar código con pruebas fallidas.
- No incorporar secretos ni credenciales.
- Utilizar Pull Requests para integrar cambios.

### Protección de la rama

La configuración objetivo de GitHub contempla:

- Requerir Pull Requests antes de incorporar cambios.
- Requerir al menos una revisión para contribuciones del equipo.
- Requerir controles automatizados satisfactorios.
- Resolver conversaciones de revisión antes del merge.
- Restringir force push.
- Restringir la eliminación de main.

La disponibilidad de estas opciones dependerá de la
configuración y del plan del repositorio en GitHub.

Mientras la protección automática no se encuentre habilitada,
estas reglas deberán respetarse mediante el acuerdo del equipo.

## Convenciones de nombres de ramas

Los nombres de ramas deberán escribirse en inglés,
utilizando minúsculas y palabras separadas por guiones.

Formato general:

```text
<type>/<short-description>
```

### Tipos de ramas

| Prefijo | Propósito |
| --- | --- |
| feat/ | Nuevas funcionalidades |
| fix/ | Corrección de errores |
| docs/ | Documentación |
| refactor/ | Refactorización |
| test/ | Pruebas automatizadas |
| chore/ | Mantenimiento y configuración |
| ci/ | Integración continua |
| perf/ | Mejoras de rendimiento |

### Ejemplos

```text
feat/hourly-demand-ingestion
feat/georef-provinces-ingestion
feat/monthly-generation-ingestion
feat/core-hourly-demand
feat/analytics-demand-model
fix/invalid-reporting-hour
docs/project-documentation
refactor/database-connectivity
test/ingestion-concurrency
ci/database-migrations
chore/update-dependencies
```

Los ejemplos representan convenciones de nombres.

No implican que todas las funcionalidades mencionadas
se encuentren implementadas actualmente.

### Nombres que deben evitarse

```text
changes
test
new-branch
final
final-v2
branch1
my-code
arreglos
```

El nombre deberá permitir comprender el propósito de
la rama sin necesidad de revisar su contenido.

## Comenzar una nueva tarea

Antes de comenzar, verificar que la tarea haya sido
acordada con el equipo.

Para contribuciones relacionadas con datasets, consultar:

[Catálogo de fuentes de datos](data-sources.md)

### Verificar el estado local

```powershell
git status
```

No cambiar de rama sin revisar previamente los cambios
locales pendientes.

### Actualizar main

```powershell
git switch main
git pull --ff-only origin main
```

La opción --ff-only evita generar automáticamente commits
de merge al actualizar la rama principal.

Si la actualización falla porque existen commits locales
divergentes, analizar la situación antes de continuar.

### Crear una rama

Ejemplo:

```powershell
git switch -c feat/monthly-generation-ingestion
```

Verificar:

```powershell
git branch --show-current
git status
```

A partir de este momento, los cambios correspondientes
a la tarea deberán realizarse en la nueva rama.

### Actualizar dependencias

```powershell
uv sync --locked
```

Verificar también si existen migraciones pendientes
en la base de datos local.

Consultar la [guía de instalación](getting-started.md).

## Convenciones de código

### Lenguaje y estilo

El código fuente deberá respetar las siguientes convenciones:

- Python 3.12.
- Nombres de variables y funciones en inglés.
- snake_case para funciones, variables y módulos.
- PascalCase para clases.
- UPPER_CASE para constantes.
- Anotaciones de tipos.
- Funciones con responsabilidades claras.
- Consultas SQL parametrizadas.
- Manejo explícito de errores.
- Cierre adecuado de recursos.

Ejemplo:

```python
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class DemandRecord:
    reporting_date: date
    reporting_hour: int
    province_name: str
    demand_mwh: Decimal
```

Este ejemplo es ilustrativo.

### Formato

El proyecto utiliza Ruff para mantener un formato consistente.

La configuración se encuentra en pyproject.toml.

Entre las convenciones configuradas se encuentran:

- Longitud de línea objetivo de 100 caracteres.
- Comillas dobles.
- Indentación mediante espacios.
- Finales de línea LF para archivos Python formateados.

No modificar estas convenciones individualmente.

### Tipado

El proyecto utiliza Mypy en modo estricto.

Las nuevas funciones y clases deberán incorporar
anotaciones de tipos apropiadas.

No utilizar Any, type: ignore o exclusiones de Mypy
únicamente para evitar resolver errores de tipado.

Las excepciones deberán contar con una justificación técnica.

## Administración de dependencias

EnergiaAR utiliza uv para administrar las dependencias.

Archivos principales:

- pyproject.toml
- uv.lock
- .python-version

### Instalar dependencias existentes

```powershell
uv sync --locked
```

### Agregar una dependencia de ejecución

Ejemplo conceptual:

```powershell
uv add nombre-paquete
```

### Agregar una dependencia de desarrollo

```powershell
uv add --dev nombre-paquete
```

### Eliminar una dependencia

```powershell
uv remove nombre-paquete
```

Los nombres utilizados son ilustrativos.

No ejecutar estos comandos sin identificar previamente
la dependencia requerida.

### Reglas

- No modificar uv.lock manualmente.
- No instalar dependencias independientemente mediante pip.
- No incorporar paquetes sin una necesidad concreta.
- Evaluar compatibilidad, mantenimiento y seguridad.
- Coordinar cambios sobre dependencias compartidas.
- Incluir pyproject.toml y uv.lock cuando corresponda.
- Documentar la finalidad de las nuevas dependencias.

Si se generan conflictos en uv.lock, resolver primero
los cambios correspondientes a pyproject.toml y regenerar
el lockfile mediante uv.

No eliminar arbitrariamente dependencias agregadas por
otros integrantes.

## Administración de migraciones SQL

Las estructuras de PostgreSQL se administran mediante
migraciones SQL versionadas.

Directorio:

```text
migrations/
```

### Convención de nombres

Formato:

```text
NNNN_<action>_<description>.sql
```

Ejemplos:

```text
0001_create_schemas.sql
0002_create_ingestion_metadata.sql
0003_seed_data_sources.sql
0004_create_provinces.sql
0005_create_staging_hourly_demand.sql
0006_register_georef_source.sql
0007_create_core_hourly_demand.sql
0008_create_analytics_star_schema.sql
```

Las migraciones anteriores forman parte de la estructura
inicial implementada.

### Coordinación de numeración

Cuando varios integrantes desarrollen pipelines en paralelo,
deberán reservar previamente los números de migraciones.

Las migraciones 0006 y 0007 corresponden a Georef y Core; la 0008 al esquema estrella. El historial Git atribuye 0008 a Agustina y la implementación de Georef/Core a Cristian. Una numeración nueva se acuerda después de revisar `migrations/`; ningún número se reserva por aparecer en un ejemplo documental.

Antes de comenzar una nueva migración:

1. Actualizar main.
2. Revisar las migraciones existentes.
3. Consultar las numeraciones reservadas.
4. Acordar el número correspondiente.
5. Crear el archivo SQL.
6. Verificar sus dependencias.
7. Probar la migración localmente.

### Reglas de migraciones

- No reutilizar números asignados.
- No modificar migraciones ya integradas sin coordinación.
- No eliminar estructuras utilizadas por otros pipelines.
- No generar cambios destructivos sin autorización.
- Mantener un orden de ejecución válido.
- Verificar restricciones e integridad referencial.
- Probar las migraciones sobre bases de datos descartables.
- Documentar dependencias entre migraciones.

### Conflictos de numeración

Dos integrantes podrían crear migraciones con el mismo
prefijo numérico desde ramas diferentes.

Git puede permitir que ambos archivos existan si sus
nombres completos son distintos.

Sin embargo, esto rompe la convención de numeración
establecida por el proyecto.

Antes del merge deberá asignarse un número único
a cada migración.

También deberán revisarse sus dependencias y el orden
real de ejecución.

Si una migración fue renombrada después de aplicarse
localmente, no deberá ejecutarse nuevamente sin analizar
el estado actual de la base de datos.

### Aplicación de migraciones

Actualmente las migraciones se ejecutan de forma ordenada
mediante el cliente psql.

El proyecto todavía no dispone de un gestor automático
de versiones de migraciones aplicadas.

Por este motivo, los integrantes deberán identificar
qué migraciones se encuentran pendientes en sus bases locales.

Consultar:

[Guía de instalación — Migraciones SQL](getting-started.md#aplicar-las-migraciones-sql)

## Controles de calidad

Antes de crear un commit relacionado con código,
ejecutar los controles correspondientes.

### Ruff

```powershell
uv run --locked ruff check .
```

### Formato

```powershell
uv run --locked ruff format --check .
```

Si se necesita aplicar formato:

```powershell
uv run --locked ruff format .
```

### Mypy

```powershell
uv run --locked mypy
```

### Pruebas automatizadas

```powershell
uv run --locked pytest
```

Durante el desarrollo podrán ejecutarse controles
específicos relacionados con la tarea.

Antes de solicitar el merge de un Pull Request,
deberá ejecutarse la validación completa.

No deshabilitar controles únicamente para permitir
que los cambios sean integrados.

## Convenciones de commits

EnergiaAR utiliza una convención basada en Conventional Commits.

Formato general:

```text
<type>(<scope>): <description>
```

El mensaje deberá escribirse en inglés.

La descripción deberá ser breve, clara y expresar
el propósito del cambio.

### Tipos de commits

| Tipo | Propósito |
| --- | --- |
| feat | Nueva funcionalidad |
| fix | Corrección de un error |
| docs | Cambios de documentación |
| refactor | Reestructuración de código |
| test | Incorporación o modificación de pruebas |
| chore | Mantenimiento |
| ci | Cambios de integración continua |
| perf | Mejoras de rendimiento |
| build | Cambios de dependencias o construcción |
| style | Cambios exclusivamente de formato |

### Scopes recomendados

```text
ingestion
cammesa
georef
metadata
database
staging
core
analytics
dashboard
cloud
config
dependencies
testing
ci
project
```

Los scopes podrán ampliarse cuando resulte necesario.

### Ejemplos de commits

```text
feat(ingestion): implement CAMMESA hourly demand pipeline

feat(georef): integrate official province catalog

feat(staging): add monthly generation table

fix(ingestion): reject invalid reporting hours

fix(database): handle connection timeout

test(ingestion): verify rollback on invalid records

refactor(metadata): simplify file registration logic

perf(ingestion): optimize bulk data loading

docs(project): document architecture and development workflow

ci(database): apply SQL migrations before integration tests

chore(dependencies): update development tools
```

Los ejemplos representan convenciones recomendadas.

No implican que los cambios correspondientes
se encuentren implementados.

### Mensajes incorrectos

```text
changes
update
fix
test
final commit
subo cambios
arreglos varios
funciona
```

Estos mensajes no permiten identificar claramente
el propósito del cambio.

### Tamaño de los commits

Los commits deberán agrupar cambios relacionados.

Un commit puede incluir código, pruebas, migraciones
y documentación cuando todos correspondan a una
misma funcionalidad.

No es necesario crear un commit por cada archivo.

Tampoco se recomienda incluir múltiples funcionalidades
independientes dentro de un único commit.

## Preparar un commit

### Revisar el estado

```powershell
git status
```

### Revisar los cambios

```powershell
git diff
```

Consultar un resumen:

```powershell
git diff --stat
```

### Agregar archivos

Agregar preferentemente los archivos relacionados
con la tarea.

Ejemplo:

```powershell
git add docs/architecture.md
git add docs/project-overview.md
```

Para agregar modificaciones de archivos ya versionados:

```powershell
git add -u
```

Este comando también puede incluir eliminaciones.

No utilizar git add . indiscriminadamente cuando
existan archivos ajenos a la tarea.

### Revisar el contenido preparado

```powershell
git diff --cached
git diff --cached --stat
git status
```

El comando git diff --cached permite revisar
los cambios que formarán parte del próximo commit.

### Retirar un archivo del staging de Git

Ejemplo:

```powershell
git restore --staged docs/architecture.md
```

Esto retira el archivo del próximo commit sin
eliminar sus modificaciones locales.

El staging de Git no debe confundirse con el schema
staging de PostgreSQL.

### Crear el commit

Ejemplo:

```powershell
git commit -m "docs(project): document technical architecture"
```

### Verificar el resultado

```powershell
git status
git log -1 --oneline
```

## Publicar una rama

La primera vez que se publica una rama:

```powershell
git push -u origin HEAD
```

La opción -u establece la relación entre la rama
local y su correspondiente rama remota.

HEAD representa la referencia actualmente seleccionada.

Para publicar commits posteriores:

```powershell
git push
```

Verificar el estado:

```powershell
git status
```

La rama deberá encontrarse sincronizada con
su correspondiente referencia remota.

## Mantener una rama actualizada

Mientras un integrante trabaja sobre una funcionalidad,
otros integrantes pueden incorporar cambios a main.

Por este motivo, se recomienda actualizar periódicamente
las ramas de trabajo.

### Obtener los cambios remotos

```powershell
git fetch origin
```

Este comando actualiza las referencias remotas locales
sin modificar automáticamente los archivos de trabajo.

### Integrar los cambios de main

Desde la rama de trabajo:

```powershell
git merge origin/main
```

Antes de ejecutar este comando deberá verificarse
que no existan cambios locales pendientes.

Si no existen conflictos, Git integrará los cambios
correspondientes.

### Estrategia acordada

El flujo predeterminado del equipo utilizará merge
para actualizar ramas de trabajo ya publicadas.

Esto evita reescribir su historial compartido.

El uso de rebase podrá evaluarse en ramas individuales
cuando el integrante comprenda sus implicaciones.

No realizar rebase sobre ramas compartidas sin coordinación.

No utilizar force push para resolver conflictos
o sincronizar cambios sin analizar previamente
las consecuencias.

## Resolver conflictos de Git

Un conflicto ocurre cuando Git no puede integrar
automáticamente determinados cambios.

Esto puede suceder cuando varios integrantes modifican
las mismas líneas o estructuras.

### Identificar conflictos

```powershell
git status
```

Visual Studio Code permite inspeccionar y resolver
los conflictos mediante su editor de código.

### Procedimiento recomendado

1. Identificar los archivos en conflicto.
2. Comprender el propósito de ambas modificaciones.
3. Consultar al otro integrante cuando sea necesario.
4. Integrar los cambios de manera coherente.
5. Eliminar los marcadores de conflicto.
6. Revisar el resultado.
7. Ejecutar los controles correspondientes.
8. Agregar los archivos resueltos.
9. Finalizar el merge.
10. Publicar los cambios.

No aceptar automáticamente una versión completa
sin comprender qué modificaciones se perderían.

### Agregar archivos resueltos

Ejemplo:

```powershell
git add docs/data-sources.md
```

Una vez resueltos todos los conflictos:

```powershell
git commit
```

Publicar:

```powershell
git push
```

### Cancelar un merge

Si se necesita cancelar un merge en curso:

```powershell
git merge --abort
```

Este comando deberá utilizarse únicamente cuando
exista un merge pendiente.

Se recomienda comenzar los merges con el directorio
de trabajo limpio.

### Archivos con mayor probabilidad de conflictos

- docs/data-sources.md
- README.md
- pyproject.toml
- uv.lock
- Migraciones SQL.
- Componentes compartidos de ingesta.
- Configuración de GitHub Actions.

La coordinación entre integrantes deberá reducir
modificaciones simultáneas innecesarias.

## Crear un Pull Request

Un Pull Request representa una solicitud para incorporar
los cambios de una rama a la rama principal.

Todos los cambios funcionales deberán presentarse
mediante este mecanismo.

### Configuración

En GitHub, seleccionar:

- Base branch: main.
- Compare branch: rama de trabajo.

Verificar que los cambios correspondan únicamente
a la tarea desarrollada.

### Título

El título deberá seguir una convención equivalente
a Conventional Commits.

Ejemplo:

```text
feat(ingestion): implement CAMMESA monthly generation pipeline
```

### Descripción general

La descripción deberá explicar:

- Qué problema resuelve.
- Qué cambios incorpora.
- Por qué se realizaron.
- Cómo se verificaron.
- Qué limitaciones permanecen.
- Qué dependencias deben considerarse.

### Plantilla general de Pull Request

```text
## Summary

Describe the purpose of this pull request.

## Changes

- Describe the implemented changes.
- Include relevant architectural decisions.

## Testing

- Describe the tests executed.
- Include observed results.

## Quality Checks

- Ruff lint:
- Ruff format:
- Mypy:
- Pytest:
- Coverage:

## Database Changes

Describe added migrations or database modifications.

## Documentation

Describe added or updated documentation.

## Known Limitations

Describe known limitations or pending improvements.

## Additional Notes

Include relevant dependencies or considerations.
```

Las secciones que no correspondan podrán indicarse
como Not applicable.

No informar resultados que no hayan sido comprobados.

Para Pull Requests relacionados con nuevos pipelines,
utilizar la plantilla específica incluida en la
[guía de implementación de ingestas](ingestion-guide.md).

### Draft Pull Requests

Cuando una funcionalidad todavía no se encuentre
terminada, podrá utilizarse un Draft Pull Request.

Esto permite:

- Compartir avances.
- Solicitar comentarios anticipados.
- Detectar problemas arquitectónicos.
- Coordinar cambios sobre componentes compartidos.

Un Draft Pull Request no representa una contribución
lista para incorporar a main.

## Integración continua

EnergiaAR utiliza GitHub Actions para ejecutar
controles automatizados.

El workflow actual contempla:

- Instalación reproducible de dependencias.
- Inicialización de PostgreSQL.
- Validación de formato mediante Ruff.
- Análisis estático mediante Ruff.
- Verificación de tipos mediante Mypy.
- Aplicación de migraciones SQL.
- Ejecución de pruebas automatizadas.
- Generación de resultados de cobertura.

El job de referencia es:

```text
Python Quality Checks
```

El workflow se ejecuta ante los eventos configurados
en GitHub Actions, incluyendo Pull Requests hacia main.

### Controles fallidos

Si GitHub Actions informa un error:

1. Abrir el Pull Request.
2. Consultar la sección de checks.
3. Identificar el paso que falló.
4. Revisar los logs.
5. Reproducir el problema localmente.
6. Corregir la causa.
7. Ejecutar nuevamente los controles.
8. Crear un commit.
9. Publicar los cambios.
10. Verificar el nuevo resultado.

### Restricciones

No se deberá incorporar un Pull Request cuando:

- Existan errores de linting.
- El formato no sea válido.
- Existan errores de tipado.
- Las migraciones fallen.
- Las pruebas fallen.
- Existan conflictos pendientes.
- Se hayan identificado problemas de seguridad.

Un workflow satisfactorio es una condición necesaria,
pero no reemplaza la revisión técnica.

## Revisión de código

La revisión de código tiene como objetivo mejorar
la calidad y consistencia de las contribuciones.

### Aspectos generales

El revisor deberá considerar:

- Cumplimiento del alcance.
- Legibilidad.
- Separación de responsabilidades.
- Reutilización de componentes.
- Manejo de errores.
- Seguridad.
- Compatibilidad con el código existente.
- Calidad de las pruebas.
- Documentación.
- Mantenibilidad.

### Aspectos específicos de pipelines

- Data Profiling.
- Contrato de datos.
- Granularidad.
- Unidades de medida.
- Validaciones.
- Detección de duplicados.
- Idempotencia.
- Trazabilidad.
- Integridad transaccional.
- Manejo de versiones.
- Resultados de carga real.

### Aspectos específicos de PostgreSQL

- Orden de migraciones.
- Tipos de datos.
- Claves primarias.
- Claves foráneas.
- Restricciones.
- Integridad referencial.
- Consultas parametrizadas.
- Impacto sobre estructuras existentes.

### Comunicación durante la revisión

Los comentarios deberán ser claros, respetuosos
y técnicamente justificados.

Las observaciones podrán clasificarse como:

| Tipo | Descripción |
| --- | --- |
| BLOCKER | Impide incorporar el cambio |
| MAJOR | Problema relevante que requiere corrección |
| MINOR | Mejora de menor impacto |
| SUGGESTION | Propuesta opcional |
| QUESTION | Solicitud de aclaración |

No todas las sugerencias deberán bloquear un merge.

Las correcciones obligatorias deberán resolverse
antes de incorporar los cambios.

## Incorporación de cambios a main

Antes del merge deberán cumplirse las condiciones
acordadas para el Pull Request.

### Checklist previo

- [ ] Alcance de la tarea cumplido.
- [ ] Código revisado.
- [ ] Migraciones coordinadas.
- [ ] Pruebas automatizadas aprobadas.
- [ ] Controles de calidad satisfactorios.
- [ ] GitHub Actions aprobado.
- [ ] Documentación actualizada.
- [ ] Conflictos resueltos.
- [ ] Observaciones obligatorias resueltas.
- [ ] Ausencia de credenciales y archivos no autorizados.
- [ ] Aprobación del responsable correspondiente.

### Estrategias de merge

GitHub puede ofrecer diferentes estrategias:

| Estrategia | Comportamiento |
| --- | --- |
| Merge commit | Conserva los commits e incorpora un commit de merge |
| Squash and merge | Consolida los commits del PR en uno |
| Rebase and merge | Reaplica los commits sobre la rama destino |

Para mantener un historial consistente, se propone
utilizar merge commit como estrategia inicial,
en continuidad con el flujo utilizado hasta el momento.

Squash and merge podrá utilizarse cuando existan
numerosos commits intermedios que no aporten valor
al historial final.

La estrategia definitiva deberá acordarse con el equipo.

No realizar merge únicamente porque GitHub indica
que no existen conflictos.

También deberán cumplirse las condiciones de calidad
y revisión correspondientes.

## Finalizar una tarea

Una vez que el Pull Request fue incorporado a main,
podrá eliminarse la rama de trabajo.

### Eliminar la rama remota

Desde GitHub, utilizar la opción:

```text
Delete branch
```

Verificar previamente que el Pull Request se encuentre
efectivamente fusionado.

Eliminar una rama incorporada no elimina los cambios
que ya forman parte de main.

### Actualizar el repositorio local

```powershell
git switch main
git pull --ff-only origin main
```

### Eliminar la rama local

Ejemplo:

```powershell
git branch -d feat/monthly-generation-ingestion
```

La opción -d incorpora una comprobación de seguridad
antes de eliminar la rama.

Si Git rechaza la eliminación después de un squash merge,
verificar que todos los cambios necesarios estén realmente
incorporados a main antes de considerar otra alternativa.

No utilizar -D automáticamente.

### Limpiar referencias remotas

```powershell
git fetch --prune
```

### Verificar el estado final

```powershell
git status
```

Resultado esperado:

```text
On branch main
Your branch is up to date with 'origin/main'.

nothing to commit, working tree clean
```

A partir de este momento podrá iniciarse una nueva tarea.

## Coordinación

El plan original reservó 0006–0007 para Cristian y 0008 para Agustina. Los commits integrados confirman Georef/Core y el esquema estrella; la carga de Analytics y el despliegue AWS cuentan con [evidencia separada](validation/aws-deployment-validation.md) del 14/12/2026. El PR de consultas SQL y README fue presentado por Fiorella aunque el plan inicial lo asignaba a Milo. Para revisiones, el plan indicaba Milo para Core, Cristian para Analytics, Agustina para infraestructura y Fiorella para entrega; la realización efectiva de esas revisiones debe comprobarse en Git o con el equipo. Los checkpoints de Crew Control (3, 4, 6, 7, 8, 9 y 10) no pueden darse por completados desde el repositorio.

Las migraciones y los componentes compartidos se coordinan antes de implementarse. Cristian Mansilla lidera la integración geográfica, Core y la integración final con Analytics; Agustina tiene asignadas la carga, validación de Analytics y el dashboard; Fiorella, el despliegue AWS. Estas asignaciones no acreditan que las etapas pendientes estén terminadas. Para seguridad y uso de IA, consultar [Contribuir](../CONTRIBUTING.md); para el estado de los datasets, [Fuentes de datos](data-sources.md).
