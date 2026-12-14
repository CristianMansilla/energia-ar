# Despliegue verificado en AWS EC2

El 14/12/2026 se desplegó EnergiaAR en Amazon EC2, región `us-east-1`, con Ubuntu 24.04.5 LTS x86_64. El repositorio está en `/home/ubuntu/energia-ar`. Durante el despliegue se verificó `494a0b7` (merge de PR #15); ese dato no identifica necesariamente el HEAD actual de GitHub. No se verificó el tipo exacto de instancia ni un costo final. La [validación AWS](validation/aws-deployment-validation.md) recoge la evidencia y sus límites; la [operación](operations.md) explica mantenimiento y respaldos. Para desarrollo en una computadora usar [instalación local](getting-started.md).

## Arquitectura y acceso

```mermaid
flowchart LR
    U[Profesores y analistas] -->|HTTPS 443| DNS[DuckDNS]
    DNS --> EC2[AWS EC2 Ubuntu]
    EC2 --> C[Caddy servicio del sistema TLS]
    C -->|127.0.0.1:4000| M[Metabase contenedor]
    M -->|red Compose: postgres:5432 usuario readonly| P[(PostgreSQL energia_ar Analytics)]
    M -->|red Compose: metabase-db:5432| D[(PostgreSQL configuración Metabase)]
    A[Administrador] -->|SSH 22 CIDR /32| EC2
    H[Python uv en EC2] -->|127.0.0.1:5432| P
```

[`compose.yaml`](../compose.yaml) define tres servicios: `postgres`, `metabase-db` y `metabase`. Los dos PostgreSQL tienen volúmenes persistentes separados. La base `energia_ar` contiene `metadata`, `staging`, `core` y `analytics`; `metabase-db` conserva usuarios, colecciones, dashboards y configuración de Metabase. No deben confundirse ni respaldarse como una sola base. Metabase se conecta a `postgres` por el nombre del servicio en la red de Compose, nunca por `localhost`. Python usa el puerto del host.

Los puertos 4000 de Metabase y 5432 de PostgreSQL están vinculados sólo a `127.0.0.1` del host. Caddy está instalado en el sistema operativo, fuera de Docker, con `/etc/caddy/Caddyfile`:

```caddyfile
energia-ar.duckdns.org {
    reverse_proxy 127.0.0.1:4000
}
```

El sitio público es [EnergiaAR](https://energia-ar.duckdns.org) y el [dashboard principal Demanda eléctrica por provincia](https://energia-ar.duckdns.org/dashboard/2-demanda-electrica-por-provincia). Ambos requieren autenticación; las credenciales se entregan por un canal privado. Profesores y analistas acceden desde el navegador sin VPN, SSH ni instalación de software. DuckDNS resuelve la IPv4 pública de EC2. Caddy gestiona certificados TLS y redirige HTTP a HTTPS; se verificó `HTTP/1.1 308 Permanent Redirect` con `Location: https://energia-ar.duckdns.org/`. La URL de sitio de Metabase quedó configurada con HTTPS. Exponer directamente 4000 evitaría el punto de entrada TLS y permitiría llegar al servicio sin pasar por el proxy. El Security Group permite TCP 22 sólo desde la IP autorizada `/32`, TCP 80 y 443 desde `0.0.0.0/0`; no tiene reglas públicas para 4000 ni 5432.

Los profesores y analistas acceden por HTTPS. Para administración o diagnóstico se puede abrir un túnel local sin alterar el acceso público:

```powershell
ssh -i "<RUTA_PEM>" -L 4000:127.0.0.1:4000 ubuntu@<IP_EC2>
```

Con el túnel activo, `http://localhost:4000` llega a Metabase. Si cambia la IP pública del administrador, actualizar la regla SSH `/32` en el Security Group. Si cambia la IPv4 pública de EC2, actualizar DuckDNS y comprobar HTTPS; no se ha verificado una Elastic IP ni una actualización DNS automática. Ver [operación](operations.md#acceso-y-diagnóstico).

## Entorno y fuentes

En EC2 se creó un `.env` propio, ignorado por Git y con permisos `600`. Las variables `POSTGRES_PASSWORD`, `POSTGRES_READONLY_PASSWORD`, `METABASE_DB_PASSWORD` y `METABASE_ENCRYPTION_SECRET_KEY` recibieron secretos independientes de 64 caracteres mediante `openssl rand -hex 32`. Para un entorno nuevo, copiar [`.env.example`](../.env.example), reemplazar los cuatro valores sin imprimirlos ni registrar credenciales en Git, y restringir permisos:

```bash
cd /home/ubuntu/energia-ar
test ! -e .env && cp .env.example .env
chmod 600 .env
# Generar cuatro valores independientes con openssl rand -hex 32.
# Introducirlos de forma privada en .env y establecer COMPOSE_PROFILES=metabase.
git check-ignore .env
stat -c '%a %n' .env
```

No ejecutar este bloque sobre un `.env` existente. Conservar una copia segura del archivo y, en particular, de `METABASE_ENCRYPTION_SECRET_KEY` para restaurar credenciales cifradas. Cambiar la contraseña en `.env` después de inicializar un volumen PostgreSQL no cambia automáticamente la contraseña dentro de la base. Las versiones observadas fueron Git 2.43.0, Docker Engine 29.10.2, Docker Compose v5.8.1, uv 0.13.15 y Python 3.12.16; las dependencias se instalaron con `uv sync --locked`. No se infiere de estas versiones un procedimiento de instalación del sistema operativo.

Se transfirieron por SCP, fuera de Git, los siguientes originales a las rutas predeterminadas de los scripts:

| Archivo | Bytes verificados |
| --- | ---: |
| `data/bronze/cammesa/excel/Demanda Horaria por Provincia.xlsx` | 9.406.323 |
| `data/bronze/cammesa/excel/Balance Mensual.xlsx` | 55.977 |
| `data/bronze/georef/json/provincias.json` | 965 |

No se desplegaron los pipelines de Combustibles Diarios ni Precios Mensuales. Comprobar tamaño o hash después de cada transferencia antes de procesar datos.

## Orden de puesta en marcha en una base nueva

Este es el orden ejecutado en AWS. Se trata de comandos separados: no existe un comando único de despliegue. Ejecutar desde `/home/ubuntu/energia-ar` con el `.env` preparado. El bucle de migraciones es **sólo para una base nueva**; no volver a ejecutarlo sobre una base existente sin identificar previamente qué archivos se aplicaron. El repositorio no mantiene historial automático de migraciones.

1. Iniciar PostgreSQL: `docker compose up -d --wait --wait-timeout 600 postgres`.
2. Aplicar 0001–0010, en orden:

   ```bash
   for migration in migrations/*.sql; do
     docker compose exec -T postgres sh -c \
       'psql -v ON_ERROR_STOP=1 --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f -' \
       < "$migration" || exit 1
   done
   ```

3. Ejecutar Georef y demanda horaria hasta Core: `uv sync --locked` y `uv run --locked python scripts/run_pipeline.py`.
4. Cargar y conciliar Analytics horario en una transacción. La carga trunca y reconstruye hechos horarios, por lo que una recarga puede bloquear lecturas:

   ```bash
   set -o pipefail
   cat sql/analytics/load_star_schema.sql sql/analytics/validate_analytics.sql |
     docker compose exec -T postgres sh -c \
       'psql -v ON_ERROR_STOP=1 --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f -'
   ```

5. Ejecutar Balance Mensual hasta Core: `uv run --locked python scripts/run_monthly_balance_pipeline.py`.
6. Cargar Analytics mensual: `uv run --locked python scripts/run_monthly_balance_analytics.py`.
7. Ejecutar la conciliación mensual e inspeccionar todas las columnas de diferencias; este SQL informa resultados y no falla automáticamente por cada desvío:

   ```bash
   docker compose exec -T postgres sh -c \
     'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f -' \
     < sql/monthly_balance/validate.sql
   ```

8. Crear el rol readonly, que lee la contraseña del entorno del contenedor `postgres`:

   ```bash
   docker compose exec -T postgres sh -c \
     'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f -' \
     < scripts/create_readonly_user.sql
   ```

9. Iniciar Metabase y su base de configuración: `docker compose --profile metabase up -d --wait --wait-timeout 600`.
10. En Metabase, conectar PostgreSQL con host `postgres`, puerto `5432`, base `energia_ar`, usuario `energia_ar_readonly` y sólo esquema `analytics`. La conexión entre contenedores usa la red de Compose. Verificar los siete objetos analíticos.
11. Configurar Caddy, DuckDNS, el Security Group y la URL pública HTTPS; validar redirección, certificado y permisos. La [guía de operación](operations.md) incluye las comprobaciones sin cambiar el servidor.

`scripts/run_pipeline.py` llega sólo a Core horario. El pipeline mensual y ambas cargas Analytics son independientes. El rol readonly de PostgreSQL, las cuentas de Metabase y los usuarios IAM de AWS son identidades diferentes.

## Permisos de Metabase verificados

Se creó la colección compartida `EnergiaAR` para dashboards e indicadores. Esta matriz refleja la configuración observada; los permisos de cada usuario dependen de todos sus grupos.

| Grupo | Consultas sobre EnergiaAR | SQL nativo | Colección EnergiaAR | Administración general |
| --- | --- | --- | --- | --- |
| Administradores | Administración | Sí | Administrar | Sí |
| EnergiaAR - Analistas | Crear | Sí | Administrar | No |
| EnergiaAR - Profesores | No | No | Ver | No |
| Todos los usuarios | No; tampoco sobre Sample Database | No | Sin acceso | No |

Agustina accedió desde otra computadora por HTTPS. Una cuenta de Profesores inició sesión en una ventana privada, abrió la colección y visualizó las cuatro pestañas y nueve preguntas del dashboard. Las preguntas guardadas mostraron “Solo lectura”; no aparecieron controles para crear consultas SQL ni para administrar la colección o Metabase. El botón global `Nuevo` puede ofrecer dashboards o documentos en espacios con escritura, como la colección personal: la restricción comprobada corresponde a consultas y a la colección compartida. El rol PostgreSQL `energia_ar_readonly` es distinto de estos grupos de Metabase. Ver [evidencia y hallazgos](validation/aws-deployment-validation.md#validación-funcional-del-dashboard).

## Costos y límites

Revisar Billing, presupuestos, créditos y cargos efectivos de EC2, EBS e IPv4 pública. No se ha demostrado que la infraestructura sea gratuita. [AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/bcm-lite-use-budget.html) emite alertas, pero no impone un tope automático de gasto: pueden acumularse cargos antes de la notificación. [Detener EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-lifecycle.html) detiene el cómputo de la instancia, pero el almacenamiento EBS y otros recursos pueden seguir generando costos. El entorno estará disponible durante el período de evaluación y podrá detenerse después para controlar costos. La operación y el apagado controlado se describen en [operación](operations.md).
