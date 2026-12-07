# Despliegue de SIMAPCI en el servidor de la universidad

Guía para alojar la página cuando TI entregue el servidor y los servicios. Todo lo que se
describe aquí se probó de punta a punta en un entorno de prueba con MySQL 8.0, OpenLDAP y
nginx: migraciones desde una base vacía, carga de las 1015 obras de la base consolidada, inicio
de sesión de profesor y de decano, rechazo de un usuario sin grupo y descarga en los tres
formatos. En producción se usa MySQL 8.4 LTS, porque la 8.0 terminó su soporte en abril de 2026.

## 1. Cómo queda

```
Navegador ──HTTPS──> [proxy de la U, si lo hay] ──> web (nginx) ──/api/──> api (FastAPI) ──> MySQL 8.4
                                                       │                        └──────────> LDAP institucional
                                                       └── página compilada (React)            └─> Crossref, OpenAlex, ORCID
```

- **Un solo dominio.** nginx sirve la página y pasa `/api/` a la API. La cookie de sesión
  (`HttpOnly`, `SameSite=Lax`) funciona sin configurar CORS entre dominios. Si la página y la
  API quedaran en dominios distintos, el navegador no enviaría la cookie y nadie podría
  iniciar sesión.
- **Solo se publica el puerto de la página** (`WEB_PORT`, 80 por defecto). La API y MySQL quedan
  en la red interna de Docker.
- **Las migraciones se aplican solas** al arrancar la API (`docker/entrypoint.sh`).
- **Versiones fijas.** La imagen instala las versiones exactas de `constraints.txt`, las mismas
  que pasaron las pruebas.
- **Protecciones en nginx:** máximo 10 intentos de inicio de sesión por minuto y por dirección
  (con 5 seguidos de margen; luego responde 429 y la pantalla pide esperar), y las cabeceras
  Content-Security-Policy, HSTS (solo por HTTPS), X-Frame-Options, X-Content-Type-Options y
  Referrer-Policy.

| Archivo | Para qué |
|---|---|
| `Dockerfile` y `docker/entrypoint.sh` | Imagen de la API: espera a MySQL, aplica migraciones y levanta uvicorn |
| `constraints.txt` | Versiones exactas de Python para producción |
| `frontend/Dockerfile` y `frontend/nginx.conf` | Compila la página y la sirve con nginx (y pasa `/api/` a la API) |
| `docker-compose.prod.yml` | Une los servicios. MySQL propio solo con `--profile db` |
| `.env.production.example` | Todas las variables de producción, con comentarios |
| `GET /api/v1/health` | Dice si la API y la base de datos responden (monitoreo) |

`docker-compose.yml` sigue siendo solo para desarrollo local (LDAP de prueba y MySQL).

## 2. Qué pedir a TI

**Servidor**
- [ ] Linux (Ubuntu 22.04 o 24.04) con 2 vCPU, 4 GB de RAM y 20 GB de disco.
- [ ] Docker Engine con el plugin de Compose (`docker compose version`).
- [ ] Acceso SSH para el equipo y salida a internet para construir las imágenes (Docker Hub, npm y PyPI).
- [ ] Puerto 80 (y 443 si el certificado va en este servidor) abierto hacia la red de la universidad.
- [ ] Salida HTTPS a `api.crossref.org`, `api.openalex.org` y `pub.orcid.org` (autocompletado por DOI, ORCID y citas).

**Dominio y HTTPS**
- [ ] Un nombre, por ejemplo `simapci.yachaytech.edu.ec`, que apunte al servidor.
- [ ] El certificado. Si TI ya tiene un proxy con HTTPS, basta con que reenvíe al puerto 80 del servidor
  y envíe `X-Forwarded-For` y `X-Forwarded-Proto`. En ese caso, pedir la IP o red de ese proxy y
  ponerla en `set_real_ip_from` de `frontend/nginx.conf`: si no, el límite de intentos de inicio de
  sesión contaría a todos los usuarios como una sola dirección.

**LDAP institucional**
- [ ] URI (preferiblemente `ldaps://…:636`) y el certificado de su CA (archivo `.pem`).
- [ ] Una cuenta de servicio de solo lectura: DN y contraseña.
- [ ] Base de usuarios y base de grupos.
- [ ] Nombre (CN) del grupo de profesores y del grupo del decano.
- [ ] Tipo de directorio: **Active Directory u OpenLDAP**. De eso dependen los filtros (sección 6).

**Base de datos** (si TI la administra; si no, se usa la incluida con `--profile db`)
- [ ] MySQL 8.4 LTS (la 8.0 ya no recibe parches de seguridad) con una base en `utf8mb4` y `utf8mb4_unicode_ci`.
- [ ] Un usuario con permisos `SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, DROP, REFERENCES` sobre esa base (las migraciones crean y modifican tablas).
- [ ] Host, puerto y que el servidor de la página pueda llegar a él.

## 3. Primer despliegue

```bash
git clone https://github.com/demivn15/SIMAPCI-YT.git simapci
cd simapci
git checkout <rama que se vaya a publicar>

cp .env.production.example .env.production
nano .env.production                 # completar con los datos de TI (sección 2)
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # valor para SECRET_KEY

mkdir -p certs && cp /ruta/ca-del-ldap.pem certs/ldap-ca.pem      # si el LDAP usa ldaps://

# Con la base de TI:
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
# Con la base incluida (DATABASE_URL con host «mysql»):
docker compose -f docker-compose.prod.yml --env-file .env.production --profile db up -d --build
```

`.env.production` y `certs/` están en `.gitignore`: no se suben a GitHub.

**Cargar la producción de la Escuela** (una vez, con la API ya levantada):

```bash
docker compose -f docker-compose.prod.yml exec api python -m scripts.demo.seed_ecmc_orcid
docker compose -f docker-compose.prod.yml exec api python -m scripts.demo.completar_openalex
```

## 4. Verificación

| Comprobación | Resultado esperado |
|---|---|
| `curl http://<servidor>/api/v1/health` | `{"status":"ok","database":"ok"}` |
| `docker compose -f docker-compose.prod.yml logs api` | `Running upgrade … -> 0010` la primera vez y luego `Application startup complete` |
| Abrir `/inicio` y recargar la página | Carga (nginx devuelve la página en cualquier ruta del portal) |
| Iniciar sesión con un profesor | Entra a «Mi panel» |
| Iniciar sesión con el decano | Ve la pestaña «Comparar docentes» |
| Iniciar sesión con alguien que no es profesor | «Usuario o contraseña incorrectos» |
| `/produccion` → Descargar en CSV, Excel y PDF | Archivo `simapci-produccion-AAAAMMDD.<ext>` |
| Equivocar la contraseña más de 6 veces seguidas | «Hiciste demasiados intentos seguidos…» (429); al minuto se puede volver a intentar |
| `curl -sI https://<dominio>/` | Cabeceras `Content-Security-Policy`, `Strict-Transport-Security` y `X-Frame-Options` |

## 5. HTTPS y la cookie de sesión

- Con HTTPS, deje `COOKIE_SECURE=true`: la cookie solo viaja cifrada.
- Si el sitio todavía se prueba por HTTP, use `COOKIE_SECURE=false` temporalmente. Con `true` y
  HTTP, el inicio de sesión responde bien pero el navegador descarta la cookie y vuelve al login.
- `BACKEND_CORS_ORIGINS` lleva el dominio público, por ejemplo `["https://simapci.yachaytech.edu.ec"]`.

## 6. LDAP según el tipo de directorio

| Directorio | Variables |
|---|---|
| OpenLDAP con `memberOf` (como el de pruebas) | Los valores por defecto |
| OpenLDAP sin `memberOf`, grupos `groupOfNames` | `LDAP_GROUP_FILTER=(&(objectClass=groupOfNames)(cn={group})(member={user_dn}))` |
| Active Directory | `LDAP_USER_FILTER=(sAMAccountName={username})` (el grupo por defecto ya usa `objectClass=group`) |

`{username}`, `{group}` y `{user_dn}` se reemplazan con los valores escapados. Con
`LDAP_TLS_CA_FILE` se valida el certificado del directorio. Sin ese valor, la conexión se
cifra pero no se comprueba con quién.

## 7. Actualizar la versión

```bash
git pull
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
```

Las migraciones nuevas se aplican solas al arrancar. Antes de actualizar, haga un respaldo.

## 8. Mantenimiento

| Cada | Qué |
|---|---|
| Mes | `docker compose -f docker-compose.prod.yml build --pull` y `up -d` (parches de las imágenes base); `pip-audit -r constraints.txt` y `npm audit --omit=dev` en `frontend/`; probar un respaldo |
| Trimestre | Actualizar dependencias: regenerar `constraints.txt` (instrucciones en el archivo) y `package-lock.json`, correr las pruebas y desplegar |
| Año | Revisar las versiones de base: Node 22 (solo para compilar la página) termina su soporte en abril de 2027 y Python 3.13 en octubre de 2029 |
| Antes de vencer | Renovar el certificado HTTPS y, si cambia, el de la CA del LDAP |

## 9. Respaldos

```bash
# Respaldo diario (cron del servidor), con la base incluida:
docker compose -f docker-compose.prod.yml exec -T mysql \
  sh -c 'mysqldump -u root -p"$MYSQL_ROOT_PASSWORD" --single-transaction "$MYSQL_DATABASE"' \
  > respaldo-$(date +%F).sql
# Restaurar:
docker compose -f docker-compose.prod.yml exec -T mysql \
  sh -c 'mysql -u root -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"' < respaldo-AAAA-MM-DD.sql
```

Con la base de TI, el respaldo lo hace TI o se usa el mismo `mysqldump` contra su host.

## 10. Problemas comunes

| Síntoma | Causa probable | Solución |
|---|---|---|
| Login: «El servicio de directorio no está disponible» (503) | URI, red o certificado del LDAP | Revisar `LDAP_SERVER_URI`, que el servidor llegue al puerto 636 y `LDAP_TLS_CA_FILE` |
| Todos reciben «Usuario o contraseña incorrectos» | Filtros que no corresponden al directorio | Sección 6 |
| Entra, pero vuelve al login enseguida | `COOKIE_SECURE=true` sirviendo por HTTP | HTTPS o `COOKIE_SECURE=false` mientras se prueba |
| `/api/v1/health` da 503 | MySQL apagado, credenciales o red | `docker compose logs api` y `DATABASE_URL` |
| La API no arranca: «La base de datos no respondió en 60 s» | Igual que la anterior | Igual que la anterior |
| Subir un PDF da 413 | Proxy de la U con límite menor | Pedir a TI al menos 26 MB (como `client_max_body_size`) |
| «Hiciste demasiados intentos seguidos» a varias personas a la vez | Hay un proxy de TI delante y nginx ve una sola IP | Configurar `set_real_ip_from` con la IP del proxy (sección 2) |
| La consola del navegador muestra «Refused to load» | La Content-Security-Policy bloquea un recurso externo nuevo | Servir el recurso desde el propio dominio o agregarlo a la CSP de `frontend/nginx.conf` |
| El autocompletado por DOI no responde | Sin salida a Crossref/OpenAlex | Abrir la salida HTTPS de la sección 2 |

## 11. Sin Docker (alternativa)

1. Python 3.13: `pip install -r requirements.txt -c constraints.txt`, variables de `.env.production.example` en `.env`.
2. `alembic upgrade head` y `uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 2 --proxy-headers` como servicio de systemd.
3. Página: `cd frontend && npm ci && VITE_API_URL=/api/v1 npm run build`, copiar `dist/` al servidor web.
4. nginx con `frontend/nginx.conf`, cambiando `root` por la carpeta de `dist/` y `proxy_pass` por `http://127.0.0.1:8000`.

## 12. En la nube (Render)

`render.yaml` aplica las migraciones al arrancar y revisa `/api/v1/health`. En la nube, la API
necesita un LDAP y un MySQL accesibles por internet. Además, la página tendría que quedar en el
mismo dominio que la API (por la cookie de sesión). Por eso se recomienda el servidor de la
universidad.
