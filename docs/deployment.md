# Despliegue en AWS (EC2 + Metabase)

Esta guía describe cómo desplegar EnergiaAR en una instancia EC2 de AWS dentro de la capa gratuita, con PostgreSQL, el pipeline y Metabase en Docker.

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
    U[Navegador] -->|"puerto 4000"| MB[Metabase]
    A[Administración] -->|"SSH, puerto 22, solo TU_IP"| EC2
    subgraph EC2["EC2 t3.small · Amazon Linux 2023"]
        MB --> MBDB[(metabase-db: configuración de Metabase)]
        MB -->|"energia_ar_readonly, solo analytics"| PG[(postgres: energia_ar)]
        P[Pipeline Python con uv] -->|"127.0.0.1:5432"| PG
    end
```

- Metabase es el único servicio expuesto a internet (puerto 4000).
- PostgreSQL publica el puerto solo en `127.0.0.1` de la instancia: no es accesible desde afuera.
- Metabase guarda su configuración (usuarios, dashboards) en una base propia, `metabase-db`, sin puerto publicado.
- Metabase lee únicamente el schema `analytics` con el usuario `energia_ar_readonly`.

## 1. Costos y reglas del Free plan

El objetivo es **costo cero**. Reglas obligatorias:

1. Cuenta de AWS nueva en el **Free plan**. Nunca elegir "Upgrade plan" ni el Paid plan.
2. No unir la cuenta a una AWS Organization ni usar Control Tower o IAM Identity Center: pasan la cuenta al plan pago. Rechazar cualquier invitación a una Organization.
3. Una sola región: **us-east-1 (N. Virginia)**. Verificarla arriba a la derecha de la consola en cada paso.
4. Una sola instancia **t3.small** (2 GB de RAM) con AMI **Amazon Linux 2023** marcada **"Free tier eligible"**.
5. Un solo volumen EBS **gp3 de 30 GB o menos**. Sin volúmenes extra, snapshots ni AMIs propias.
6. Sin Elastic IP, Load Balancer, NAT Gateway, RDS, S3, CloudWatch detallado ni otros servicios. Todo corre en la EC2 con Docker.
7. En el lanzamiento, **Credit specification: Standard**. Las t3 vienen en modo *Unlimited*, que cobra el uso de CPU por encima de la línea base.
8. La **IPv4 pública** tiene un costo por hora. En el Free plan se descuenta de los créditos de la cuenta y no de la tarjeta. Es necesaria para acceder desde internet.
9. Si cualquier pantalla muestra un precio, un botón "Upgrade" o una opción sin "Free tier eligible", **detenerse** y revisar antes de continuar.

Las alertas de presupuesto no bloquean el gasto: solo avisan. Mientras haya créditos que cubran el consumo, el Zero-Spend Budget puede no dispararse. Por eso hay que revisar también **Billing and Cost Management → Credits**, y **Free Tier**.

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
3. Permissions: **Attach policies directly** → `AdministratorAccess`. Es una cuenta de un solo administrador y hace falta acceso a EC2 y Budgets. No crear access keys: no se usan.
4. **Create user** y guardar el *Console sign-in URL* (`https://<ID_CUENTA>.signin.aws.amazon.com/console`).
5. Cerrar sesión de root e ingresar con el usuario IAM.
6. Menú de la cuenta → **Security credentials** → **Assign MFA device** → *Authenticator app*.

Desde acá se trabaja siempre con el usuario IAM. Root solo se usa para tareas que lo exigen.

## 3. Zero-Spend Budget

Región: los presupuestos son globales, pero conviene seguir en **us-east-1**.

1. Consola → **Billing and Cost Management** → **Budgets** → **Create budget**.
2. **Use a template (simplified)** → **Zero spend budget**.
3. Nombre: `zero-spend`. Email: el propio.
4. **Create budget**.

Los dos primeros presupuestos de la cuenta no tienen costo. Revisar además **Billing and Cost Management → Credits** y **Free Tier** al menos una vez por día mientras la instancia esté encendida.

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
3. **Inbound rules**, solo estas dos:

| Type | Port | Source | Uso |
| --- | --- | --- | --- |
| SSH | 22 | **My IP** (`<TU_IP>/32`) | Administración |
| Custom TCP | 4000 | `0.0.0.0/0` | Metabase |

4. Outbound rules: dejar la regla por defecto.
5. **Create security group**.

No abrir el 5432 ni el 3000.

### Si cambia la IP de tu casa

SSH va a dejar de conectar (timeout). Para actualizar la regla:

1. **EC2** → **Security Groups** → `energia-ar-sg` → **Edit inbound rules**.
2. En la regla SSH, Source → **My IP** (la consola completa la IP actual).
3. **Save rules**.

Metabase sigue funcionando para todos aunque cambie tu IP: la regla del 4000 no depende de ella.

## 6. Instancia EC2

Región: **us-east-1**.

1. **EC2** → **Instances** → **Launch instances**.
2. Name: `energia-ar`.
3. AMI: **Amazon Linux 2023 AMI**, arquitectura **64-bit (x86)**. Confirmar la etiqueta **"Free tier eligible"**.
4. Instance type: **t3.small**. Confirmar la etiqueta **"Free tier eligible"**.
5. Key pair: `energia-ar`.
6. Network settings → **Edit**: VPC default, **Auto-assign public IP: Enable**, *Select existing security group* → `energia-ar-sg`.
7. Configure storage: **1 volumen**, **20 GiB**, **gp3** (máximo 30 GiB). Sin volúmenes adicionales.
8. **Advanced details**:
   - **Credit specification: Standard**.
   - **Detailed CloudWatch monitoring: Disable**.
   - Resto por defecto.
9. Revisar el **Summary**: 1 instancia, t3.small, 1 volumen gp3 ≤ 30 GiB. Si aparece un costo estimado o algo sin "Free tier eligible", detenerse.
10. **Launch instance**.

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

Con 2 GB de RAM, el swap evita que el sistema mate procesos cuando Metabase y el pipeline coinciden:

```bash
sudo dd if=/dev/zero of=/swapfile bs=1M count=2048 status=progress
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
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

TODO(Cristian): si el comando único pasa a ejecutarse dentro de Docker, este paso no es necesario.

## 8. Código y configuración

### 8.1 Clonar el repositorio

El repositorio es público, así que no hace falta token ni deploy key:

```bash
cd ~
git clone https://github.com/CristianMansilla/energia-ar.git
cd energia-ar
```

Para probar una rama antes del merge: `git switch <rama>`. Para actualizar después de un merge: `git switch main && git pull`.

### 8.2 Crear el .env con contraseñas nuevas

```bash
cp .env.example .env
chmod 600 .env

for var in POSTGRES_PASSWORD POSTGRES_READONLY_PASSWORD METABASE_DB_PASSWORD; do
  sed -i "s|^${var}=.*|${var}=$(openssl rand -base64 24 | tr -d '/+=')|" .env
done

sed -i 's|^#COMPOSE_PROFILES=.*|COMPOSE_PROFILES=metabase|' .env
sed -i 's|^METABASE_BIND_ADDRESS=.*|METABASE_BIND_ADDRESS=0.0.0.0|' .env

grep -v PASSWORD .env
grep -c change_me .env
```

- Cada contraseña se genera con `openssl rand -base64 24`. El `tr` quita `/`, `+` y `=` para evitar problemas al copiarlas.
- `grep -c change_me .env` debe devolver `0`.
- `COMPOSE_PROFILES=metabase` hace que `docker compose up` levante también Metabase.
- `METABASE_BIND_ADDRESS=0.0.0.0` publica el 4000 hacia afuera. El Security Group decide quién llega.
- Guardar las contraseñas en un gestor de contraseñas (`grep PASSWORD .env`). La de `POSTGRES_READONLY_PASSWORD` se usa al conectar Metabase.

PostgreSQL toma `POSTGRES_PASSWORD` y `METABASE_DB_PASSWORD` solo la primera vez que crea su volumen. Cambiarlas después en el `.env` no cambia la contraseña real de la base.

### 8.3 Subir el Excel y el JSON (scp desde Windows)

Los archivos no están en Git. Desde PowerShell en la PC local:

```powershell
$key = "$env:USERPROFILE\.ssh\energia-ar.pem"

ssh -i $key ec2-user@<IP> "mkdir -p energia-ar/data/bronze/cammesa/excel energia-ar/data/bronze/georef/json"

scp -i $key "C:\ruta\a\Demanda Horaria por Provincia.xlsx" ec2-user@<IP>:energia-ar/data/bronze/cammesa/excel/
scp -i $key "C:\ruta\a\provincias.json" ec2-user@<IP>:energia-ar/data/bronze/georef/json/
```

Verificar que llegaron completos, comparando los hashes:

```powershell
Get-FileHash "C:\ruta\a\Demanda Horaria por Provincia.xlsx" -Algorithm SHA256
```

```bash
sha256sum ~/energia-ar/data/bronze/cammesa/excel/*.xlsx ~/energia-ar/data/bronze/georef/json/*.json
```

## 9. Levantar los servicios

En la EC2, dentro de `~/energia-ar`:

```bash
docker compose up -d --wait --wait-timeout 600
docker compose ps
```

Deben aparecer `postgres`, `metabase-db` y `metabase` como `healthy`. La primera vez Metabase tarda entre 1 y 3 minutos.

Comprobar desde otra red (por ejemplo, el celular con datos móviles): `http://<IP>:4000`.

## 10. Cargar los datos

Orden: migraciones → usuario de solo lectura → comando único → validación.

### 10.1 Migraciones

TODO(Cristian): confirmar si el comando único aplica las migraciones. Si las aplica, saltear este paso.

Aplicarlas una sola vez, en orden, sobre la base nueva. No hay un registro de migraciones aplicadas, así que no se repiten sobre una base existente: después de un `git pull` se aplican solo las nuevas.

```bash
for migration in migrations/*.sql; do
  echo "Applying $migration"
  docker compose exec -T postgres sh -c \
    'psql -v ON_ERROR_STOP=1 --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
    < "$migration" || break
done
```

### 10.2 Usuario de solo lectura

Se ejecuta después de las migraciones. Las 4 tablas de `analytics` las crea la migración 0008 (`CREATE TABLE IF NOT EXISTS`) y `sql/analytics/` las llena con `INSERT ... SELECT`, sin borrarlas ni recrearlas. Por eso los permisos que otorga el script se mantienen después de cada carga. Además, mediante *default privileges*, el script cubre tablas que se creen más adelante. Es idempotente: se puede volver a correr, por ejemplo para rotar la contraseña.

```bash
docker compose exec -T postgres sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < scripts/create_readonly_user.sql
```

La última consulta del script debe mostrar `t | t | f | f | f | f`.

Las *default privileges* se aplican a las tablas que crea el rol que ejecuta el script (`POSTGRES_USER`, `energia_ar_admin`). Es el mismo rol con el que corren las migraciones, la carga y la validación de `analytics`.

### 10.3 Comando único

```bash
uv sync --locked
```

TODO(Cristian): completar con el comando único.

Con 2 GB de RAM, conviene detener Metabase mientras corre la carga y volver a iniciarlo al terminar:

```bash
docker compose stop metabase
# comando único
docker compose start metabase
```

### 10.4 Validación

La validación está en `sql/analytics/validate_analytics.sql`:
- Compara el conteo de filas (`COUNT(*)`) y la suma de `demand_mwh` entre `core.hourly_demand` y `analytics.fact_hourly_demand`.
- Si coinciden, muestra OK y termina con código 0. Si hay cualquier diferencia, falla con un error.

El comando único la ejecuta al final de la carga. Para repetirla a mano:

```bash
docker compose exec -T postgres sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < sql/analytics/validate_analytics.sql
echo "exit=$?"   # esperado: exit=0
```

Verificar además los volúmenes esperados:

```bash
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT count(*) AS provinces FROM core.provinces;                  -- esperado: 24
SELECT count(*) AS hourly_demand FROM core.hourly_demand;          -- esperado: 739200
SELECT count(*) AS fact_rows FROM analytics.fact_hourly_demand;    -- esperado: 739200
\dt analytics.*
SQL
```

Comprobar el acceso por red con la contraseña, igual que lo hace Metabase:

```bash
RO_PASS=$(grep '^POSTGRES_READONLY_PASSWORD=' .env | cut -d= -f2-)
ro() { docker compose exec -T -e PGPASSWORD="$RO_PASS" metabase-db \
  psql -h postgres -U energia_ar_readonly -d energia_ar -c "$1"; }

ro "SELECT count(*) FROM analytics.fact_hourly_demand;"   # funciona
ro "SELECT count(*) FROM core.hourly_demand;"             # permission denied
ro "CREATE TABLE analytics.write_test (id int);"          # read-only transaction
```

## 11. Configurar Metabase

### 11.1 Setup inicial (admin)

1. Abrir `http://<IP>:4000`.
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
| Base de datos | `energia_ar` |
| Usuario | `energia_ar_readonly` |
| Contraseña | valor de `POSTGRES_READONLY_PASSWORD` |
| Esquemas | **Solo estos** → `analytics` |
| SSL | desactivado (la conexión no sale de la instancia) |

Guardar, y luego **Sincronizar el esquema de la base de datos ahora**. En **Explorar datos → EnergiaAR** deben aparecer `dim_date`, `dim_hour`, `dim_province` y `fact_hourly_demand`.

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

TODO(Agustina): nombre de la colección del dashboard.

Al cambiar la raíz, Metabase pregunta si aplicar el cambio también a las subcolecciones. Revisar después que la colección del dashboard haya quedado en **Ver** para Profesores. **Guardar cambios**.

### 11.5 Comprobar con el usuario de profesores

En una ventana de incógnito, entrar a `http://<IP>:4000` con `<EMAIL_PROFESORES>`:

- Se ve la colección del dashboard y el dashboard "Demanda eléctrica por provincia" carga con datos en sus 4 pestañas.
- Los filtros de año, mes y provincia funcionan.
- No aparece el lápiz de **Editar dashboard**.
- En **+ Nuevo** no aparecen *Pregunta* ni *Consulta SQL*.
- Al abrir una tarjeta no se puede modificar ni guardar la consulta.
- No se ven otras colecciones ni la sección **Admin**.

## 12. Guardia hasta la corrección

- La instancia queda encendida hasta la corrección. No hacer *Stop*: al volver a encenderla cambia la IP pública.
- Un *Reboot* conserva la IP. Docker y los contenedores arrancan solos (`systemctl enable docker` y `restart: unless-stopped`).
- Si la IP cambia: tomar la nueva *Public IPv4 address* en la consola de EC2 y avisar a quien mantiene el link en el informe y en Crew Control.
- Revisar una vez por día **Billing → Credits**, **Free Tier** y el email del budget.

## 13. Solución de problemas

| Problema | Revisar |
| --- | --- |
| Metabase no responde apenas se levanta | Es normal: tarda 1–3 minutos la primera vez. `docker compose logs -f metabase` hasta ver *Metabase Initialization COMPLETE*. |
| No abre desde afuera | Security Group con el 4000 desde `0.0.0.0/0`; `METABASE_BIND_ADDRESS=0.0.0.0` en `.env`; `docker compose ps` con `metabase` *healthy*; usar `http://` y no `https://`. |
| SSH da timeout | Cambió tu IP: actualizar la regla del 22 (sección 5). |
| Se queda sin memoria o se reinicia Metabase | `docker stats --no-stream` y `free -h`; confirmar el swap (sección 7.3). Metabase usa ~1,2–1,4 GB aunque el heap esté limitado a 768 MB (`JAVA_OPTS`), por el resto de la memoria de Java. Detenerlo durante la carga (sección 10.3) y no levantar otros servicios. |
| `permission denied` al usar `docker` | El usuario no tomó el grupo `docker`: `exit` y volver a conectarse por SSH. |
| El usuario de solo lectura no ve tablas de `analytics` | Volver a correr el script (sección 10.2) y, en Metabase, *Sincronizar esquema*. Si el dueño de la tabla (`\dt analytics.*`) no es `POSTGRES_USER`, ajustar `analytics_owner` en el script. |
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
