# Operación de EnergiaAR en EC2

Esta guía reúne procedimientos **recomendados** para administrar el despliegue [verificado el 14/12/2026](validation/aws-deployment-validation.md). Los comandos siguientes no implican que ya se hayan ejecutado respaldos, reinicios o apagados. Ejecutarlos sólo con autorización operativa y confirmar el estado antes y después. La [guía de despliegue](deployment.md) describe el orden de instalación y la arquitectura.

## Acceso y diagnóstico

Desde una terminal local, con la clave PEM resguardada fuera del repositorio:

```powershell
ssh -i "<RUTA_PEM>" ubuntu@<IP_EC2>
```

El Security Group admite SSH por TCP 22 únicamente desde una IP administrativa autorizada con CIDR `/32`. Si esa IP cambia, actualizar la regla en EC2 → Security Groups → regla de entrada SSH → origen `<NUEVA_IP>/32`. No abrir 22 a todo Internet para resolver un bloqueo. El acceso de profesores y analistas se realiza por [HTTPS](https://energia-ar.duckdns.org), sin túnel. Para diagnóstico local alternativo:

```powershell
ssh -i "<RUTA_PEM>" -L 4000:127.0.0.1:4000 ubuntu@<IP_EC2>
```

Conectado a la instancia, desde `/home/ubuntu/energia-ar`:

```bash
cd /home/ubuntu/energia-ar
docker compose --profile metabase ps
curl --fail --silent http://127.0.0.1:4000/api/health
docker compose --profile metabase logs --tail=100 postgres
docker compose --profile metabase logs --tail=100 metabase-db
docker compose --profile metabase logs --tail=100 metabase
free -h
df -h /
docker stats --no-stream
sudo systemctl status caddy --no-pager
sudo journalctl -u caddy -n 100 --no-pager
```

El endpoint devolvió `{"status":"ok"}` en la validación inicial. Evitar volcar `.env` o tokens en logs compartidos.

## HTTPS y DNS

Comprobar DNS, redirección, certificado y respuesta pública después de cambios de red o Caddy:

```bash
getent ahostsv4 energia-ar.duckdns.org
curl -I http://energia-ar.duckdns.org/
curl -I https://energia-ar.duckdns.org/
echo | openssl s_client -connect energia-ar.duckdns.org:443 -servername energia-ar.duckdns.org 2>/dev/null | openssl x509 -noout -subject -issuer -dates
sudo caddy validate --config /etc/caddy/Caddyfile
```

La redirección HTTP `308` y la URL HTTPS fueron verificadas el 14/12/2026; el certificado debe seguir comprobándose periódicamente. Si cambia la IPv4 pública de EC2, consultar su valor actual en la consola, actualizar el registro de DuckDNS mediante el método privado de la cuenta y verificar que DNS resuelve a esa IPv4 antes de probar HTTPS. No incluir el token DuckDNS en el repositorio, historial de terminal ni tickets. No consta una Elastic IP ni un actualizador automático. [AWS indica](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/Stop_Start.html) que una instancia puede recibir otra IPv4 pública al detenerse e iniciarse.

## Respaldos y restauración

**Recomendado, aún no acreditado como ejecutado.** Guardar cifrados, fuera de la instancia, respaldos de las dos bases y comprobar periódicamente una restauración en un entorno aislado. `pg_dump` con formato custom produce un respaldo lógico consistente de cada base; ejecutar los comandos en una terminal privada, sin publicar el archivo ni sus credenciales:

```bash
cd /home/ubuntu/energia-ar
backup_dir="$HOME/energia-ar-backups/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -m 700 -p "$backup_dir"
set -e
set -C
docker compose exec -T postgres sh -c \
  'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  > "$backup_dir/energia_ar.dump"
docker compose --profile metabase exec -T metabase-db sh -c \
  'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  > "$backup_dir/metabase.dump"
chmod 600 "$backup_dir/energia_ar.dump" "$backup_dir/metabase.dump"
docker compose exec -T postgres pg_restore --list < "$backup_dir/energia_ar.dump" >/dev/null
docker compose --profile metabase exec -T metabase-db pg_restore --list < "$backup_dir/metabase.dump" >/dev/null
```

Una lista legible no demuestra que la restauración funcione: probarla en bases desechables aisladas antes de depender del respaldo. Los archivos fuente Bronze, `.env` y `METABASE_ENCRYPTION_SECRET_KEY` requieren resguardo seguro por separado. Conservar la misma clave al restaurar Metabase; perderla puede impedir recuperar credenciales cifradas. Registrar fecha, versión y destino de cada respaldo, y aplicar una política de retención aprobada.

## Actualizaciones y reinicios

Antes de actualizar código, revisar el commit, el respaldo reciente, las migraciones aún no aplicadas y la compatibilidad de los datos. En una base existente **no** repetir el bucle 0001–0010. Los pipelines y cargas Analytics se invocan por separado según [despliegue](deployment.md#orden-de-puesta-en-marcha-en-una-base-nueva). Para reiniciar sin borrar volúmenes:

```bash
cd /home/ubuntu/energia-ar
docker compose --profile metabase restart
docker compose --profile metabase ps
curl --fail --silent http://127.0.0.1:4000/api/health
```

`docker compose down -v` elimina los volúmenes de las bases y no forma parte de este procedimiento. Si se modifica el `Caddyfile`, validarlo antes de recargar: `sudo caddy validate --config /etc/caddy/Caddyfile`; luego `sudo systemctl reload caddy` y volver a verificar HTTPS. No se realizaron estos cambios como parte de la documentación.

## Apagado controlado y costos

**Procedimiento recomendado para después del período de evaluación; no ejecutado aquí.** El entorno permanece disponible durante la evaluación. Confirmar con el equipo su finalización, generar y verificar los respaldos requeridos —en especial `metabase-db`, que conserva el dashboard y los permisos—, conservar `.env` y los originales, y registrar el estado de los servicios. Después, usar EC2 → Instances → Instance state → **Stop instance** para detener el cómputo conservando la instancia y sus volúmenes. **Terminate instance** elimina la instancia y puede implicar la eliminación de volúmenes según su configuración; no usarlo como equivalente de Stop ni sin una decisión explícita sobre retención. Al volver a iniciar, revisar la IPv4 pública, actualizar DuckDNS si cambió, y comprobar `docker compose --profile metabase ps`, el health endpoint, Caddy, el acceso HTTPS y el [dashboard principal](https://energia-ar.duckdns.org/dashboard/2-demanda-electrica-por-provincia).

Revisar en Billing and Cost Management los cargos efectivos, créditos, EBS, IPv4 pública y presupuesto. [Detener una instancia](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-lifecycle.html) puede dejar costos de almacenamiento u otros recursos. [AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/bcm-lite-use-budget.html) alerta sobre umbrales; no es un límite automático y la notificación puede llegar después de acumular gastos. No se ha confirmado que este despliegue sea gratuito.
