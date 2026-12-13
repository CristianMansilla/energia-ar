# Despliegue en AWS (EC2 + Metabase)

Esta guía describe un **procedimiento previsto**, no un despliegue verificado. El repositorio define PostgreSQL y, mediante el perfil opcional `metabase`, Metabase y su base interna. El comando publicado ejecuta ingestas y Core; la población de Analytics y el dashboard aún requieren trabajo. La elegibilidad y los costos de AWS se comprueban en la cuenta antes de aprovisionar.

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
    subgraph EC2["Objetivo: EC2 · Amazon Linux 2023"]
        MB --> MBDB[(metabase-db: configuración de Metabase)]
        MB -->|"energia_ar_readonly, solo analytics"| PG[(postgres: energia_ar)]
        P[Pipeline Python con uv] -->|"127.0.0.1:5432"| PG
    end
```

- En el despliegue objetivo, Metabase sería el único servicio publicado a internet (puerto configurable, 4000 por defecto). No se verificó un servicio público activo.
- PostgreSQL publica el puerto solo en `127.0.0.1` de la instancia: no es accesible desde afuera.
- Metabase guarda su configuración (usuarios, dashboards) en una base propia, `metabase-db`, sin puerto publicado.
- El script `create_readonly_user.sql` prepara un rol que sólo lee `analytics`; comprobar sus permisos efectivos en la instancia antes de conectar Metabase.

## 1. Costos y elegibilidad de AWS

Antes de crear recursos, revisar en la propia cuenta la elegibilidad vigente de EC2, EBS, IPv4 pública y créditos. La etiqueta «Free tier eligible» y el saldo de créditos **no garantizan costo cero** durante toda la evaluación. Consultar la [documentación de EC2 Free Tier](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html) y los importes efectivos en Billing. No asumir que la cuenta, región, tipo de instancia o recursos accesorios tienen las mismas condiciones que las previstas en el plan original.

La configuración objetivo usa una sola región, una instancia con memoria suficiente para PostgreSQL y Metabase, un volumen EBS y sin servicios adicionales salvo necesidad justificada. Comprobar el costo estimado, el modo de créditos de CPU de instancias T, la IPv4 pública y el almacenamiento antes de confirmar. Revisar Billing y créditos durante la operación. Un presupuesto envía avisos y **no detiene automáticamente los cargos**.

El acceso público descrito en esta guía usa **HTTP sin cifrado TLS**. SSH restringido y PostgreSQL no público no protegen las credenciales del navegador en tránsito. Evaluar HTTPS o un acceso privado antes de tratarlo como despliegue seguro para producción.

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
| Custom TCP | 4000 | `0.0.0.0/0` | Metabase |

4. Outbound rules: dejar la regla por defecto.
5. **Create security group**.

No abrir el 5432 ni el 3000.

### Si cambia la IP de tu casa

SSH va a dejar de conectar (timeout). Para actualizar la regla:

1. **EC2** → **Security Groups** → `energia-ar-sg` → **Edit inbound rules**.
2. En la regla SSH, Source → **My IP** (la consola completa la IP actual).
3. **Save rules**.

Si Metabase está desplegado, el acceso por 4000 no depende de la IP del administrador; la regla SSH sí. Publicar 4000 en `0.0.0.0/0` permite llegar desde cualquier origen y requiere evaluar el riesgo.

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
- Sin ese perfil, `docker compose up` levanta solo `postgres`. Para un entorno local que usa únicamente PostgreSQL, las variables `METABASE_*` no necesitan configurarse; `POSTGRES_READONLY_PASSWORD` se configura cuando se vaya a ejecutar el script del usuario de solo lectura. Las variables `POSTGRES_*` de la base principal sí deben estar configuradas.
- `METABASE_BIND_ADDRESS=0.0.0.0` publica el 4000 hacia afuera. El Security Group decide quién llega.
- Guardar las contraseñas en un gestor de contraseñas; no mostrarlas en terminal, logs ni capturas. La de `POSTGRES_READONLY_PASSWORD` se usa al conectar Metabase.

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

El comando `scripts/run_pipeline.py` **no aplica migraciones**. Aplicar 0001–0008 en orden antes de ejecutarlo.

Aplicarlas una sola vez, en orden, sobre la base nueva. No hay un registro de migraciones aplicadas, así que no se repiten sobre una base existente: después de un `git pull` se aplican solo las nuevas.

```bash
for migration in migrations/*.sql; do
  echo "Applying $migration"
  docker compose exec -T postgres sh -c \
    'psql -v ON_ERROR_STOP=1 --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
    < "$migration" || exit 1
done
```

### 10.2 Usuario de solo lectura

`scripts/create_readonly_user.sql` se ejecuta manualmente después de las migraciones; el comando único del pipeline no lo llama. La migración 0008 crea cuatro tablas persistentes de `analytics`; sus scripts de población aún no figuran publicados. El script concede `SELECT` sobre las tablas existentes y *default privileges* para las futuras que cree el mismo rol. También permite rotar la contraseña al volver a ejecutarlo. Verificar los permisos efectivos antes de usar Metabase.

```bash
docker compose exec -T postgres sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < scripts/create_readonly_user.sql
```

La última consulta del script debe mostrar `t | t | f | f | f | f`.

Las *default privileges* se aplican sólo a tablas creadas por el rol que ejecuta el script (`POSTGRES_USER` en este procedimiento). Si otro rol crea tablas de Analytics, revisar sus permisos.

### 10.3 Comando publicado hasta Core

Instalar las dependencias y ejecutar el flujo manual de Georef, CAMMESA, equivalencias y Core:

```bash
uv sync --locked
uv run --locked python scripts/run_pipeline.py
```

El comando comprueba archivos y conectividad; admite `--georef-file`, `--cammesa-file` y `--help`. No carga Analytics ni configura Metabase. En una instancia con memoria ajustada, se puede detener Metabase antes de la carga con `docker compose stop metabase` y volver a iniciarlo al terminar con `docker compose start metabase`; comprobar luego `docker compose ps`.

### 10.4 Validación de Core y permisos

El comando principal termina en Core. Consultar los conteos reales sin asumir que Analytics ya contiene hechos:

```bash
docker compose exec -T postgres sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT count(*) FROM core.provinces;
SELECT count(*) FROM core.province_aliases;
SELECT count(*) FROM core.hourly_demand;
SELECT count(*) FROM analytics.fact_hourly_demand;
SQL
```

La validación histórica de Core con los archivos de referencia obtuvo 24, 22 y 739.200 filas, respectivamente. Una tabla de hechos vacía es esperable antes de ejecutar [la carga Analytics](../sql/analytics/load_star_schema.sql). Ejecutar esa carga y [su conciliación](../sql/analytics/validate_analytics.sql) en una misma transacción; el script de conciliación comprueba conteo y suma total. La validación completa por provincia, fecha, hora y valor se realizó además en una base aislada, no en la instancia de despliegue.

El script de solo lectura debe mostrar `t | t | f | f | f | f` para conexión, uso de Analytics, creación y uso de los otros schemas. Comprobar además desde la red Docker que el rol puede consultar Analytics y recibe denegación en Core, Metadata y Staging. Evitar mostrar la contraseña durante la comprobación.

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

Guardar, y luego **Sincronizar el esquema de la base de datos ahora**. En **Explorar datos → EnergiaAR** deben aparecer las cuatro tablas de Analytics. Antes de crear tarjetas, confirmar que sus dimensiones y hechos tengan los datos previstos; las tablas pueden existir vacías.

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

En una ventana de incógnito, entrar a `http://<IP>:4000` con `<EMAIL_PROFESORES>`:

- Una vez construido, se ve la colección del dashboard y sus cuatro pestañas cargan con datos. Esta comprobación permanece pendiente.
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
| No abre desde afuera | Security Group con el 4000 desde `0.0.0.0/0`; `METABASE_BIND_ADDRESS=0.0.0.0` en `.env`; `docker compose ps` con `metabase` *healthy*; usar `http://` y no `https://`. |
| SSH da timeout | Cambió tu IP: actualizar la regla del 22 (sección 5). |
| Se queda sin memoria o se reinicia Metabase | `docker stats --no-stream` y `free -h`; confirmar el swap (sección 7.3). El heap de 768 MB (`JAVA_OPTS`) no limita toda la memoria de Java. Detenerlo durante la carga (sección 10.3) y no levantar otros servicios. |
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
