# Despliegue en AWS (EC2 + Metabase)

Esta guía describe un **procedimiento previsto para AWS**, no un despliegue verificado. La [validación funcional local](validation/infrastructure-smoke-test.md) comprobó PostgreSQL, Metabase y los dos modelos Analytics en un proyecto Compose aislado. El comando principal llega hasta Core horario; las cargas Analytics y Balance Mensual se ejecutan por separado. Los dashboards definitivos, la capacidad de una instancia EC2 y el acceso docente siguen pendientes.

Nunca se escriben en esta guía ni en el repositorio la IP, el link, los usuarios ni las contraseñas reales. Se usan placeholders:

| Placeholder | Significado |
| --- | --- |
| `<IP>` | IP pública de la instancia EC2 |
| `<TU_IP>` | IP pública de la conexión de quien administra la instancia |
| `<USUARIO_IAM>` | Usuario IAM de quien administra la cuenta |
| `<RUTA_PEM>` | Ruta local del archivo `.pem` |
| `<EMAIL_PROFESORES>` | Email (usuario) de Metabase para los profesores |

Las credenciales reales se comparten solo por el canal privado del equipo (tarea de Crew Control).

## Arquitectura del despliegue

```mermaid
flowchart LR
    U[Navegador por túnel SSH] -->|"puerto 4000"| MB[Metabase]
    A[Administración] -->|"SSH, puerto 22, solo TU_IP"| EC2
    subgraph EC2["Objetivo: EC2 · Amazon Linux 2023"]
        MB --> MBDB[(metabase-db: configuración de Metabase)]
        MB -->|"energia_ar_readonly, solo analytics"| PG[(postgres: energia_ar)]
        P[Pipeline Python con uv] -->|"127.0.0.1:5432"| PG
    end
```

- En el despliegue objetivo, Metabase escucha en el puerto configurable 4000 por defecto. Inicialmente se mantiene en `127.0.0.1` y se accede mediante túnel SSH; publicarlo requiere resolver antes HTTPS o un acceso privado para quienes lo usarán. No se verificó un servicio público activo.
- PostgreSQL publica el puerto solo en `127.0.0.1` de la instancia: no es accesible desde afuera.
- Metabase guarda su configuración (usuarios, dashboards) en una base propia, `metabase-db`, sin puerto publicado.
- El script `create_readonly_user.sql` prepara un rol que sólo lee `analytics`; comprobar sus permisos efectivos en la instancia antes de conectar Metabase.

## 1. Costos y elegibilidad de AWS

Antes de crear recursos, revisar en la propia cuenta la elegibilidad vigente de EC2, EBS, IPv4 pública y créditos. La etiqueta «Free tier eligible» y el saldo de créditos **no garantizan costo cero** durante toda la evaluación. Consultar la [documentación de EC2 Free Tier](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html) y los importes efectivos en Billing. No asumir que la cuenta, región, tipo de instancia o recursos accesorios tienen las mismas condiciones que las previstas en el plan original.

La configuración objetivo usa una sola región, una instancia con memoria suficiente para PostgreSQL y Metabase, un volumen EBS y sin servicios adicionales salvo necesidad justificada. Comprobar el costo estimado, el modo de créditos de CPU de instancias T, la [IPv4 pública](https://aws.amazon.com/vpc/pricing/) y el almacenamiento antes de confirmar. Las instancias T3 pueden iniciar en modo Unlimited por defecto; confirmar explícitamente **Standard** para el plan de control de costos y revisar la [documentación de créditos](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-performance-instances-unlimited-mode-concepts.html). Revisar Billing y créditos durante la operación. [AWS advierte](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html) que los avisos de presupuesto pueden llegar después del cargo: **no detienen automáticamente los gastos**.

Publicar Metabase por **HTTP sin TLS** expondría credenciales del navegador en tránsito. El acceso administrativo inicial de esta guía usa un túnel SSH. Para acceso docente externo, definir HTTPS o un acceso privado antes de introducir credenciales reales por una conexión pública. La prueba local con SSL desactivado se limitó a la red Docker de ese equipo; no demuestra seguridad de un servicio público.

## 2. Cuenta: MFA en root y usuario IAM

### 2.1 MFA en la cuenta root

1. Iniciar sesión como root.
2. Menú de la cuenta (arriba a la derecha) → **Security credentials**.
3. **Assign MFA device** → *Authenticator app* → escanear el QR con la app (Google Authenticator, Microsoft Authenticator, Authy) → ingresar dos códigos consecutivos.

### 2.2 Acceso de IAM a la facturación

Para que el usuario IAM pueda ver Billing y Budgets:

1. Como root: menú de la cuenta → **Account**.
2. Sección **IAM user and role access to Billing information** → **Edit** → **Activate IAM Access** → **Update**.

### 2.3 Usuario IAM con MFA

1. Consola → **IAM** → **Users** → **Create user**.
2. User name: `<USUARIO_IAM>`. Marcar **Provide user access to the AWS Management Console** → *I want to create an IAM user* → contraseña personalizada.
3. Permissions: **Attach policies directly** → `AdministratorAccess` según el plan académico de un solo administrador. Este permiso es amplio; revisar una política más limitada para un uso prolongado o de producción. No crear access keys: no se usan.
4. **Create user** y guardar el *Console sign-in URL* (`https://<ID_CUENTA>.signin.aws.amazon.com/console`).
5. Cerrar sesión de root e ingresar con el usuario IAM.
6. Menú de la cuenta → **Security credentials** → **Assign MFA device** → *Authenticator app*.

Desde acá se trabaja siempre con el usuario IAM. Root solo se usa para tareas que lo exigen.

## 3. Zero-Spend Budget

Antes de aprovisionar, entrar a **Billing and Cost Management → Budgets → Create budget** y crear un **Zero-Spend Budget** con aviso de gasto real superior a cero. Cuando la consola y el historial de la cuenta lo permitan, añadir una alerta de gasto proyectado superior a cero o un presupuesto de costo mensual separado. Confirmar destinatario y recepción del aviso. Las previsiones pueden requerir suficiente historial y las alertas pueden llegar después de que se genere un cargo: consultar la [guía oficial de Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-best-practices.html) y revisar Billing, créditos y Free Tier al menos una vez al día mientras la instancia esté encendida.

## 4. Key pair (.pem)

Región: **us-east-1**.

1. **EC2** → **Network & Security** → **Key pairs** → **Create key pair**.
2. Name: `energia-ar`. Type: `ED25519`. Format: `.pem`.
3. El navegador descarga `energia-ar.pem`. Moverlo a `%USERPROFILE%\.ssh\`, que queda fuera de OneDrive y fuera del repositorio. No guardarlo dentro de la carpeta del proyecto ni en carpetas sincronizadas.

Restringir los permisos en Windows (PowerShell). Sin esto, `ssh` rechaza la clave:

```powershell
$key = "$env:USERPROFILE\.ssh\energia-ar.pem"
icacls $key /inheritance:r
icacls $key /grant:r "$($env:USERNAME):(R)"
icacls $key
```

El resultado debe mostrar un solo permiso: el usuario actual con `(R)`. En Linux o macOS el equivalente es `chmod 400 energia-ar.pem`.

## 5. Security Group

Región: **us-east-1**.

1. **EC2** → **Security Groups** → **Create security group**.
2. Name: `energia-ar-sg`. VPC: la default.
3. **Inbound rules**, para el despliegue previsto:

| Type | Port | Source | Uso |
| --- | --- | --- | --- |
| SSH | 22 | **My IP** (`<TU_IP>/32`) | Administración |
| Custom TCP | 4000 | Sin regla al inicio | Abrir sólo después de definir acceso seguro a Metabase |

4. Outbound rules: dejar la regla por defecto.
5. **Create security group**.

No abrir el 5432 ni el 3000.

### Si cambia la IP de tu casa

SSH va a dejar de conectar (timeout). Para actualizar la regla:

1. **EC2** → **Security Groups** → `energia-ar-sg` → **Edit inbound rules**.
2. En la regla SSH, Source → **My IP** (la consola completa la IP actual).
3. **Save rules**.

Con Metabase ligado a `127.0.0.1`, el acceso administrativo usa SSH y depende de la IP autorizada para el puerto 22. Abrir 4000 en `0.0.0.0/0` permitiría conexiones desde cualquier origen; hacerlo sólo después de configurar HTTPS u otro acceso seguro y comprobar permisos.

## 6. Instancia EC2

Región: **us-east-1**.

1. **EC2** → **Instances** → **Launch instances**.
2. Name: `energia-ar`.
3. AMI prevista: **Amazon Linux 2023 AMI**, arquitectura **64-bit (x86)**. Confirmar compatibilidad, elegibilidad y costo.
4. Instance type previsto: **t3.small** (2 GB). Confirmar en la cuenta la elegibilidad y el costo antes de elegirlo.
5. Key pair: `energia-ar`.
6. Network settings → **Edit**: VPC default, **Auto-assign public IP: Enable**, *Select existing security group* → `energia-ar-sg`.
7. Configure storage: **1 volumen**, **20 GiB**, **gp3** (máximo 30 GiB). Sin volúmenes adicionales.
8. **Advanced details**:
   - **Credit specification: Standard**.
   - **Detailed CloudWatch monitoring: Disable**.
   - Resto por defecto.
9. Revisar el **Summary** y la estimación de costos de todos los recursos. Detenerse si la cuenta no cumple el presupuesto acordado.
10. **Launch instance** únicamente después de aprobar la configuración y el costo previstos.

Cuando el estado sea *Running* y los *Status checks* estén en verde, copiar la **Public IPv4 address**: es `<IP>`.

Conectarse desde PowerShell:

```powershell
ssh -i "$env:USERPROFILE\.ssh\energia-ar.pem" ec2-user@<IP>
```

La primera vez pregunta si se confía en el host: responder `yes`.

## 7. Preparar la instancia

Todos los comandos de esta sección se ejecutan en la EC2.

### 7.1 Git y Docker

```bash
sudo dnf update -y
sudo dnf install -y git docker
sudo systemctl enable --now docker
sudo usermod -aG docker ec2-user
exit
```

Volver a conectarse por SSH para que el grupo `docker` tome efecto, y verificar:

```bash
docker run --rm hello-world
```

### 7.2 Docker Compose v2

Amazon Linux 2023 no incluye el plugin de Compose. Se instala como plugin de la CLI:

```bash
sudo mkdir -p /usr/local/lib/docker/cli-plugins
sudo curl -fSL \
  "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
docker compose version
```

### 7.3 Swap de 2 GB persistente

El swap puede mitigar picos de memoria, pero no reemplaza RAM ni garantiza que Metabase y las cargas funcionen simultáneamente en una instancia de 2 GiB. Crear el archivo una sola vez y evitar entradas duplicadas en `/etc/fstab`:

```bash
if [ ! -e /swapfile ]; then
  sudo dd if=/dev/zero of=/swapfile bs=1M count=2048 status=progress
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
fi
if ! sudo swapon --noheadings --raw --output NAME | grep -Fxq /swapfile; then
  sudo swapon /swapfile
fi
if ! grep -Eq '^/swapfile[[:space:]]+none[[:space:]]+swap[[:space:]]' /etc/fstab; then
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
fi
free -h
```

`free -h` debe mostrar `Swap: 2.0Gi`.

### 7.4 uv

El pipeline se ejecuta en la instancia con uv, igual que en local. uv descarga la versión de Python del proyecto:

```bash
curl -LsSf https://astral.sh/uv/0.13.13/install.sh | sh
source ~/.bashrc
uv --version
```

El comando publicado se ejecuta en el host de la EC2 con uv y requiere Python 3.12; no corre dentro de Docker. PostgreSQL sí corre en un contenedor.

## 8. Código y configuración

### 8.1 Clonar el repositorio

El repositorio es público, así que no hace falta token ni deploy key:

```bash
cd ~
git clone https://github.com/CristianMansilla/energia-ar.git
cd energia-ar
```

Para probar una rama antes del merge: `git switch <rama>`. Para actualizar después de un merge: `git switch main && git pull`.

### 8.2 Crear el .env con secretos separados

```bash
[ ! -e .env ] || { echo '.env ya existe; no sobrescribir'; exit 1; }
cp .env.example .env
chmod 600 .env
uv run --locked python - <<'PY'
from pathlib import Path
from secrets import token_hex

path = Path('.env')
lines = path.read_text(encoding='utf-8').splitlines()
secret_names = {
    'POSTGRES_PASSWORD',
    'POSTGRES_READONLY_PASSWORD',
    'METABASE_DB_PASSWORD',
    'METABASE_ENCRYPTION_SECRET_KEY',
}
seen = set()
for index, line in enumerate(lines):
    name, separator, _ = line.partition('=')
    if separator and name in secret_names:
        lines[index] = f'{name}={token_hex(32)}'
        seen.add(name)
if seen != secret_names:
    raise SystemExit('Faltan variables de secretos en .env.example')
path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
print('Secretos configurados: nombres verificados; valores ocultos')
PY

# Verificar presencia sin imprimir valores.
for var in POSTGRES_PASSWORD POSTGRES_READONLY_PASSWORD METABASE_DB_PASSWORD METABASE_ENCRYPTION_SECRET_KEY; do
  grep -Eq "^${var}=.+" .env || { echo "Falta $var"; exit 1; }
done
if grep -q 'change_me' .env; then echo 'Queda un placeholder en .env'; exit 1; fi
```

- El script usa `secrets.token_hex(32)` para generar valores independientes y no los imprime. Guardar las tres contraseñas y `METABASE_ENCRYPTION_SECRET_KEY` en un gestor de secretos antes de depender de ese entorno; conservar la misma clave de cifrado al restaurar la configuración de Metabase.
- Activar el perfil con `docker compose --profile metabase ...` o definiendo `COMPOSE_PROFILES=metabase`. Sin perfil, `docker compose up` sólo inicia `postgres`; en ese uso local no se necesitan las variables `METABASE_*`. `POSTGRES_READONLY_PASSWORD` se necesita al ejecutar el script del rol, y las variables `POSTGRES_*` de la base principal sí deben configurarse.
- `METABASE_BIND_ADDRESS=127.0.0.1` y `METABASE_PORT=4000` son los valores iniciales. `METABASE_JAVA_OPTS=-Xmx768m` limita el heap, no toda la memoria de Metabase. `POSTGRES_PORT` controla el puerto del host para PostgreSQL; dentro de Docker sigue siendo 5432.
- `POSTGRES_DB`, `POSTGRES_USER` y `POSTGRES_PASSWORD` son obligatorios para `postgres`; `POSTGRES_HOST` y `POSTGRES_PORT` configuran al cliente Python. `POSTGRES_READONLY_PASSWORD` se necesita al ejecutar el script del rol. `METABASE_DB_NAME`, `METABASE_DB_USER`, `METABASE_DB_PASSWORD` y `METABASE_ENCRYPTION_SECRET_KEY` se configuran al activar Metabase; nombre y usuario de la base interna tienen valores predeterminados en Compose, pero la contraseña y la clave deben conservarse.
- No mostrar secretos en terminal, logs ni capturas. El administrador de Metabase, el administrador PostgreSQL, `energia_ar_readonly` y el usuario de `metabase-db` son identidades distintas.

PostgreSQL toma `POSTGRES_PASSWORD` y `METABASE_DB_PASSWORD` solo la primera vez que crea cada volumen. Cambiarlas después en `.env` no cambia la contraseña real de esas bases. En desarrollo local basta el servicio `postgres`; el smoke test usó un proyecto, base, puertos, volúmenes y secretos separados; EC2 requerirá secretos propios persistentes. No reutilizar el `.env` de otro entorno.

### 8.3 Subir los tres archivos Bronze (scp desde Windows)

Los archivos no están en Git. Desde PowerShell en la PC local:

```powershell
$key = "$env:USERPROFILE\.ssh\energia-ar.pem"

ssh -i $key ec2-user@<IP> "mkdir -p energia-ar/data/bronze/cammesa/excel energia-ar/data/bronze/georef/json"

scp -i $key "C:\ruta\a\Demanda Horaria por Provincia.xlsx" ec2-user@<IP>:energia-ar/data/bronze/cammesa/excel/
scp -i $key "C:\ruta\a\Balance Mensual.xlsx" ec2-user@<IP>:energia-ar/data/bronze/cammesa/excel/
scp -i $key "C:\ruta\a\provincias.json" ec2-user@<IP>:energia-ar/data/bronze/georef/json/
```

Verificar que llegaron completos, comparando los hashes:

```powershell
Get-FileHash "C:\ruta\a\Demanda Horaria por Provincia.xlsx" -Algorithm SHA256
Get-FileHash "C:\ruta\a\Balance Mensual.xlsx" -Algorithm SHA256
Get-FileHash "C:\ruta\a\provincias.json" -Algorithm SHA256
```

```bash
sha256sum \
  ~/energia-ar/data/bronze/cammesa/excel/'Demanda Horaria por Provincia.xlsx' \
  ~/energia-ar/data/bronze/cammesa/excel/'Balance Mensual.xlsx' \
  ~/energia-ar/data/bronze/georef/json/provincias.json
```

## 9. Levantar los servicios

En la EC2, dentro de `~/energia-ar`, iniciar primero PostgreSQL. Metabase se inicia después de las cargas para reducir la presión de memoria:

```bash
docker compose up -d --wait --wait-timeout 600 postgres
docker compose ps
```

En este punto debe aparecer `postgres` como `healthy`. El smoke test local sí arrancó los tres servicios juntos; este orden de despliegue evita mantener Metabase activo durante las cargas iniciales en una instancia de memoria limitada.

## 10. Cargar los datos

Orden: migraciones → Core horario → carga y conciliación horaria → Core mensual → Analytics y conciliación mensual → usuario readonly → Metabase. El [smoke test local](validation/infrastructure-smoke-test.md) verificó funcionalmente el recorrido; no se ejecutó aún en AWS.

### 10.1 Migraciones

El comando `scripts/run_pipeline.py` **no aplica migraciones**. Aplicar **0001–0010** en orden antes de ejecutar cualquier pipeline.

Aplicarlas una sola vez, en orden, sobre la base nueva. No hay un registro de migraciones aplicadas, así que no se repiten sobre una base existente: después de un `git pull` se aplican solo las nuevas.

```bash
for migration in migrations/*.sql; do
  echo "Applying $migration"
  docker compose exec -T postgres sh -c \
    'psql -v ON_ERROR_STOP=1 --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f -' \
    < "$migration" || exit 1
done
```

`-f -` hace que `psql` trate la entrada estándar como archivo; así `--single-transaction` envuelve **cada migración** en su propia transacción, según el [contrato de `psql`](https://www.postgresql.org/docs/current/app-psql.html). Las migraciones 0001–0010 no contienen `BEGIN`/`COMMIT` propios. No volver a ejecutar el bucle completo sobre una base existente: registrar qué archivos se aplicaron y ejecutar sólo los nuevos tras revisar sus dependencias. El repositorio aún no tiene una tabla de historial de migraciones.

### 10.2 Demanda horaria hasta Core

Instalar dependencias y ejecutar el flujo manual de Georef, CAMMESA, equivalencias y Core desde el host:

```bash
uv sync --locked || exit 1
uv run --locked python scripts/run_pipeline.py || exit 1
```

El comando acepta `--georef-file` y `--cammesa-file` para rutas distintas, pero no aplica migraciones, no carga Analytics ni ejecuta Balance Mensual. Una falla detiene el procedimiento; revisar `metadata.ingestion_runs` antes de continuar.

### 10.3 Analytics horario y conciliación

Ejecutar los dos SQL publicados **en una misma transacción**; si la conciliación falla, se revierte también la carga. El SQL valida conteo y suma total, no todas las claves fila por fila.

```bash
set -o pipefail
test -r sql/analytics/load_star_schema.sql &&
  test -r sql/analytics/validate_analytics.sql || exit 1
cat sql/analytics/load_star_schema.sql sql/analytics/validate_analytics.sql |
  docker compose exec -T postgres sh -c \
    'psql -v ON_ERROR_STOP=1 --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f -' || exit 1
```

La carga horaria usa `TRUNCATE` seguido de `INSERT` dentro de esta transacción: una reejecución conserva el resultado lógico, pero reescribe hechos y puede bloquear lecturas. La validación por provincia, fecha, hora y valor se comprobó en una base aislada; el script publicado sólo comprueba conteo y suma.

### 10.4 Balance Mensual hasta Analytics

El dataset mensual es independiente del Core horario, aunque se ejecute después en esta secuencia. Su comando hasta Core acepta `--file`; la carga Analytics es otro comando. La conciliación mensual es un informe SQL: **inspeccionar** sus columnas de diferencias, pues no lanza una excepción por cualquier diferencia detectada.

```bash
uv run --locked python scripts/run_monthly_balance_pipeline.py \
  --file 'data/bronze/cammesa/excel/Balance Mensual.xlsx' || exit 1
uv run --locked python scripts/run_monthly_balance_analytics.py || exit 1
docker compose exec -T postgres sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f -' \
  < sql/monthly_balance/validate.sql || exit 1
```

### 10.5 Usuario de solo lectura y verificaciones

`scripts/create_readonly_user.sql` se ejecuta manualmente tras las migraciones y cargas; ningún pipeline lo llama. Concede `SELECT` sobre las siete tablas Analytics actuales y privilegios predeterminados para futuras tablas creadas por el mismo rol. Reaplicarlo también permite rotar la contraseña; verificar después los permisos efectivos. Si otro rol crea tablas, revisar sus grants.

```bash
docker compose exec -T postgres sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f -' \
  < scripts/create_readonly_user.sql || exit 1

docker compose exec -T postgres sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT count(*) AS provincias FROM core.provinces;
SELECT count(*) AS alias FROM core.province_aliases;
SELECT count(*) AS core_horario FROM core.hourly_demand;
SELECT count(*) AS hechos_horarios FROM analytics.fact_hourly_demand;
SELECT count(*) AS core_mensual FROM core.monthly_balance_values;
SELECT count(*) AS hechos_mensuales FROM analytics.fact_monthly_balance;
SELECT count(*) AS fechas FROM analytics.dim_date;
SELECT count(*) AS horas FROM analytics.dim_hour;
SELECT count(*) AS provincias_dim FROM analytics.dim_province;
SELECT count(*) AS meses FROM analytics.dim_monthly_balance_month;
SELECT count(*) AS metricas FROM analytics.dim_monthly_balance_metric;
SELECT has_schema_privilege('energia_ar_readonly', 'analytics', 'USAGE') AS analytics_usage,
       has_schema_privilege('energia_ar_readonly', 'core', 'USAGE') AS core_usage,
       has_table_privilege('energia_ar_readonly', 'analytics.fact_hourly_demand', 'SELECT') AS select_horario,
       has_table_privilege('energia_ar_readonly', 'analytics.fact_monthly_balance', 'SELECT') AS select_mensual,
       has_table_privilege('energia_ar_readonly', 'analytics.fact_hourly_demand', 'INSERT') AS insert_horario;
SQL

docker compose ps
```

Con los archivos de referencia, esperar 24 jurisdicciones, 22 alias, 739.200 Core y hechos horarios, 506 Core y hechos mensuales; dimensiones horarias de 1.400 fechas, 24 horas y 24 jurisdicciones, y dimensiones mensuales de 46 meses y 11 métricas. Son **valores de referencia**, no constantes para nuevas versiones. El script readonly debe informar `t | t | f | f | f | f` para conexión, uso de Analytics, creación y uso de otros schemas. Probar también desde un cliente de la red interna que el rol lee ambos hechos y recibe denegación en Core. Los comandos de salud y recursos se ejecutan después de iniciar Metabase (sección 11); no sustituyen una prueba de capacidad en EC2.

## 11. Configurar Metabase

Después de verificar los datos y crear el rol readonly, iniciar el perfil opcional y comprobar salud y recursos:

```bash
docker compose --profile metabase up -d --wait --wait-timeout 600
docker compose ps
curl --fail --silent http://127.0.0.1:4000/api/health
docker stats --no-stream
docker inspect -f '{{.Name}} OOMKilled={{.State.OOMKilled}} RestartCount={{.RestartCount}}' \
  "$(docker compose --profile metabase ps -q metabase)"
```

La primera inicialización puede tardar. Mantener el puerto ligado a `127.0.0.1` hasta disponer de HTTPS o acceso privado. Para administrar desde la PC, abrir en **otra terminal local** un túnel SSH y dejarlo activo:

```powershell
ssh -i "$env:USERPROFILE\.ssh\energia-ar.pem" -L 4000:127.0.0.1:4000 ec2-user@<IP>
```

Mientras el túnel esté activo, usar `http://localhost:4000` en esa PC. El acceso de profesores exige resolver por separado un canal seguro; el túnel administrativo no demuestra acceso docente.

### 11.1 Setup inicial (admin)

1. Abrir `http://localhost:4000` por el túnel SSH.
2. Idioma: Español.
3. Crear la cuenta de administración con una contraseña fuerte.
4. En "Agregar datos", elegir **lo haré después** (la conexión se hace en el paso siguiente).
5. Admin → **Bases de datos** → *Sample Database* → **Eliminar**, para que no aparezca en la instancia.

Quien arme el dashboard necesita su propia cuenta: Admin → **Personas** → **Invitar**, en el grupo *Administradores*.

### 11.2 Conexión a analytics

Admin → **Bases de datos** → **Agregar base de datos**:

| Campo | Valor |
| --- | --- |
| Tipo | PostgreSQL |
| Nombre a mostrar | EnergiaAR |
| Host | `postgres` (nombre del servicio en Docker, no `localhost`) |
| Puerto | `5432` |
| Base de datos | valor de `POSTGRES_DB` (`energia_ar` en el ejemplo) |
| Usuario | `energia_ar_readonly` |
| Contraseña | valor de `POSTGRES_READONLY_PASSWORD` |
| Esquemas | **Solo estos** → `analytics` |
| SSL | desactivado (la conexión no sale de la instancia) |

Guardar, y luego **Sincronizar el esquema de la base de datos ahora**. En **Explorar datos → EnergiaAR** deben aparecer las **siete tablas** de Analytics. Antes de crear tarjetas, confirmar que sus dimensiones y hechos contienen los datos previstos. La conexión usa `energia_ar_readonly`; el usuario administrador de Metabase y el de la base interna `metabase-db` son distintos.

Las [nueve consultas horarias](dashboard-queries.sql) y las [seis consultas mensuales](monthly-balance-dashboard-queries.sql) sirven para construir tarjetas. En el smoke test se ejecutaron desde Metabase una consulta de conteo de ambos hechos y una consulta provincial de prueba; **no** se construyeron las quince tarjetas ni los dashboards definitivos. Año y mes pueden filtrar ambos modelos; **provincia corresponde únicamente a la demanda horaria**. Balance Mensual es agregado nacional y usa, según la tarjeta, filtros de lado o concepto.

### 11.3 Grupo y usuario de profesores

1. Admin → **Personas** → **Grupos** → **Crear un grupo**: `Profesores`.
2. Admin → **Personas** → **Invitar a alguien**: nombre, `<EMAIL_PROFESORES>`, grupo `Profesores`. Sin servidor de email, Metabase muestra una contraseña temporal: copiarla para Crew Control.

### 11.4 Permisos (solo ver, no editar)

Los permisos de Metabase se suman: cada usuario recibe el permiso más amplio entre sus grupos. Todo usuario pertenece a *Todos los usuarios*, así que ese grupo también se restringe.

**Datos** (Admin → **Permisos** → **Datos**):

| Grupo | Base EnergiaAR: Ver datos | Crear consultas |
| --- | --- | --- |
| Todos los usuarios | Puede ver | **No** |
| Profesores | Puede ver | **No** |

Hacer lo mismo con cualquier otra base que quede listada. **Guardar cambios**.

**Colecciones** (Admin → **Permisos** → **Colecciones**):

| Colección | Todos los usuarios | Profesores |
| --- | --- | --- |
| Nuestra analítica (raíz) | Sin acceso | Sin acceso |
| `<COLECCIÓN DEL DASHBOARD>` | Sin acceso | **Ver** (no "Curar") |

El nombre de la colección se define al construir el dashboard; aún no está verificado en el repositorio.

Al cambiar la raíz, Metabase pregunta si aplicar el cambio también a las subcolecciones. Revisar después que la colección del dashboard haya quedado en **Ver** para Profesores. **Guardar cambios**.

### 11.5 Comprobar con el usuario de profesores

**Antes de la entrega**, resolver el acceso seguro de los docentes y comprobarlo con una cuenta de profesor en una ventana de incógnito. El túnel SSH administrativo no sustituye esta prueba. Entrar con `<EMAIL_PROFESORES>` y verificar:

- Una vez construido, se ven las pestañas definitivas del dashboard con datos. Esta comprobación permanece pendiente.
- Los filtros de año, mes y provincia funcionan.
- No aparece el lápiz de **Editar dashboard**.
- En **+ Nuevo** no aparecen *Pregunta* ni *Consulta SQL*.
- Al abrir una tarjeta no se puede modificar ni guardar la consulta.
- No se ven otras colecciones ni la sección **Admin**.

## 12. Guardia hasta la corrección

- Si se despliega, acordar con el equipo cuánto tiempo debe permanecer disponible para la corrección. Al detener y reiniciar puede cambiar la IP pública.
- Un *Reboot* conserva la IP. Docker y los contenedores arrancan solos (`systemctl enable docker` y `restart: unless-stopped`).
- Si la IP cambia: tomar la nueva *Public IPv4 address* en la consola de EC2 y avisar a quien mantiene el link en el informe y en Crew Control.
- Revisar periódicamente **Billing**, créditos y alertas mientras existan recursos activos.

## 13. Solución de problemas

| Problema | Revisar |
| --- | --- |
| Metabase no responde apenas se levanta | Es normal: tarda 1–3 minutos la primera vez. `docker compose logs -f metabase` hasta ver *Metabase Initialization COMPLETE*. |
| No abre por el túnel SSH | Comprobar que SSH conecta desde la IP autorizada, que el túnel sigue activo, que `METABASE_BIND_ADDRESS=127.0.0.1` y que `metabase` está *healthy*. No publicar HTTP para resolver este problema. |
| SSH da timeout | Cambió tu IP: actualizar la regla del 22 (sección 5). |
| Se queda sin memoria o se reinicia Metabase | `docker stats --no-stream` y `free -h`; confirmar el swap (sección 7.3). El heap de 768 MB (`JAVA_OPTS`) no limita toda la memoria de Java. Para recargas posteriores, considerar detener Metabase mientras se cargan datos y comprobar su salud al reanudarlo. |
| `permission denied` al usar `docker` | El usuario no tomó el grupo `docker`: `exit` y volver a conectarse por SSH. |
| El usuario de solo lectura no ve tablas de `analytics` | Volver a correr el script (sección 10.5) y, en Metabase, *Sincronizar esquema*. Si el dueño de la tabla (`\dt analytics.*`) no es `POSTGRES_USER`, ajustar `analytics_owner` en el script. |
| El script falla con `POSTGRES_READONLY_PASSWORD` | Falta en `.env` o sigue en `change_me`. Corregir y ejecutar `docker compose up -d postgres` para que el contenedor la tome. |
| `password authentication failed` en Metabase | Usar la contraseña de `POSTGRES_READONLY_PASSWORD` y host `postgres`. |

## 14. Checklist de baja (después de la corrección)

1. **EC2 → Instances** → seleccionar `energia-ar` → **Instance state → Terminate** (no solo *Stop*) → confirmar.
2. **EC2 → Elastic Block Store → Volumes**: no debe quedar ningún volumen.
3. **EC2 → Snapshots** y **AMIs**: vacíos.
4. **EC2 → Elastic IPs**: vacío.
5. Borrar el Security Group `energia-ar-sg` y el key pair `energia-ar` (no tienen costo, pero no se usan más).
6. Revisar **todas las regiones** con **EC2 Global View** (en el panel de EC2): 0 instancias, 0 volúmenes, 0 snapshots, 0 Elastic IPs.
7. **Billing and Cost Management → Bills** y **Credits**: sin cargos pendientes.
8. Borrar el `.pem` local cuando ya no haga falta.
