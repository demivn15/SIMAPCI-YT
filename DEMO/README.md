# Video demo de SIMAPCI

`SIMAPCI-demo.mp4` muestra el sistema funcionando, de punta a punta, en unos 4 min 30 s. El video
se genera solo: cada escena es una prueba E2E de Playwright con aserciones reales (`expect`),
grabada contra el backend real (FastAPI + MySQL) y el OpenLDAP de prueba de Docker, sin mocks
de red. Al final, los clips se unen con ffmpeg.

Solo se dibujan aparte las tarjetas de título (`assets/card.html`) y la pantalla de la escena 13
(`assets/terminal.html`). Esa pantalla muestra la salida real de `pytest -q`, `npx vitest run` y
de las escenas 00–12 de esta misma corrida. La salida no se edita: solo se cambia la ruta de la
carpeta personal por `~`.

`SIMAPCI-demo.srt` trae los subtítulos con los títulos y los rótulos de cada escena.

## Requisitos

- Docker Desktop, Python 3.12 con el `venv` del repositorio y Node 22 o superior.
- Internet: la escena 5 consulta Crossref y la carga de demo consulta OpenAlex.
- ffmpeg no hace falta instalarlo: viene en `ffmpeg-static` y `ffprobe-static`.

## Cómo regenerar el video

1. Levanta el sistema desde la raíz del repositorio:

   ```bash
   docker compose up -d                                   # MySQL 8 y OpenLDAP de prueba
   alembic upgrade head
   python -m scripts.demo.seed_ecmc_orcid                 # 50 profesores y 1015 productos verificados
   python -m scripts.demo.completar_openalex              # citas y colaboración (internet)
   LDAP_DEAN_GROUP_CN=ship_crew uvicorn app.main:app      # backend en :8000
   cd frontend && npm run dev                             # frontend en :5173
   ```

   - `seed_ecmc_orcid --reset` **solo borra** lo que cargó el script. Para empezar de cero,
     corre `--reset` y después el script sin `--reset`.
   - En una consola de Windows que no está en UTF-8, los scripts de carga se caen al imprimir
     tildes. Antes de correrlos, define `PYTHONIOENCODING=utf-8`.
   - Si tu `.env` ya define `LDAP_DEAN_GROUP_CN=ship_crew` (está en `.env.example`), no hace falta
     pasarlo al arrancar uvicorn.

2. Genera el video:

   ```bash
   cd DEMO
   npm install
   npx playwright install chromium
   npm run demo
   ```

   `npm run demo` (`scripts/demo.mjs`) hace todo en orden:
   1. Comprueba que el backend y el frontend responden.
   2. Deja la base en un estado conocido (`scripts/prepare_demo_db.py`):
      - borra la cuenta `hermes`, con sus productos y notificaciones;
      - borra cualquier producto con el DOI de la demo;
      - asigna el rol de Revisor a `professor`.

      No toca los datos de la ECMC.
   3. Genera el PDF de la escena 7 (`scripts/generar_pdf_proyecto.py`).
   4. Corre `pytest -q` y `npx vitest run` y guarda su salida en `build/test-output/`. Con
      `npm run demo -- --skip-unit` reutiliza la última salida guardada.
   5. Corre las escenas 00–12 y guarda la salida de Playwright. Luego corre las escenas 13 y 14.
   6. Une los clips (`scripts/build-video.mjs`):
      - normaliza cada clip a 1920×1080 y 30 fps, en H.264 sin audio (`-preset veryfast
        -crf 23`, `+faststart`);
      - los concatena;
      - comprueba que el video dure como máximo 4:45 y pese menos de 50 MB. Si se pasa del peso,
        sube el CRF de 2 en 2.

   Se puede repetir las veces que haga falta. La corrida completa tarda unos 9 minutos. Antes de grabar comprueba que Crossref responda: la escena 5 lo consulta en vivo.

Otros comandos:

| Comando | Qué hace |
|---|---|
| `npm run prepare-db` | Solo deja la base en el estado inicial de la demo |
| `npm run capture-tests` | Solo corre pytest y vitest y guarda su salida |
| `npm run scenes` | Solo corre las escenas (sin unir el video) |
| `npm run build-video` | Une los clips que ya están en `build/clips` |

Variables opcionales:

| Variable | Por defecto |
|---|---|
| `DEMO_FRONTEND_URL` | `http://localhost:5173` |
| `DEMO_API_URL` | `http://localhost:8000` |
| `DEMO_SLOWMO` | `200` ms |
| `DEMO_DATE` | `Diciembre de 2026` (fecha de la portada) |
| `DEMO_CRF` | `23` |

## Cuentas

Solo se usan las cuentas ficticias del LDAP de prueba (`rroemhild/test-openldap`).

| Actor | Usuario / contraseña | De dónde sale el rol |
|---|---|---|
| Profesor | `hermes` / `hermes` | Grupo LDAP `admin_staff` (`LDAP_PROFESSOR_GROUP_CN`). La cuenta se borra antes de grabar, así que la escena 4 es un primer acceso real |
| Revisor | `professor` / `professor` | El rol `reviewer` no viene de LDAP: el login lo conserva si ya está en la base, pero el repositorio no trae cómo asignarlo. Lo hace `scripts/asignar_revisor.py` (idempotente). La cuenta debe pasar el control de grupos del login, por eso es una de `admin_staff` |
| Decano | `fry` / `fry` | Grupo LDAP `ship_crew` (`LDAP_DEAN_GROUP_CN`). Entra con el rol `dean` |

## Guion

| # | Escena | HU | Inicio | Duración |
|---|---|---|---|---|
| 00 | Portada | — | 0:00 | 3 s |
| 01 | Dashboard de la Escuela (visitante) | HU09, HU10 | 0:03 | 21 s |
| 02 | Catálogo público y filtros | HU05, HU06 | 0:24 | 24 s |
| 03 | Redes de colaboración | HU09 | 0:48 | 14 s |
| 04 | Login LDAP del profesor (primer acceso) | HU01, HU02 | 1:02 | 20 s |
| 05 | Registro con autocompletado por DOI | HU03 | 1:22 | 30 s |
| 06 | Validación de duplicado | HU07 | 1:52 | 19 s |
| 07 | Proyecto desde PDF | HU04 | 2:11 | 22 s |
| 08 | Revisión del Revisor (Swagger) | HU12 | 2:33 | 33 s |
| 09 | Notificación al profesor (Swagger) | HU08 | 3:07 | 22 s |
| 10 | El producto aparece en el catálogo | HU12 | 3:29 | 12 s |
| 11 | Vista del Decano: comparar profesores | Rol Decano | 3:41 | 24 s |
| 12 | Descarga filtrada (estado real) | HU11 | 4:05 | 10 s |
| 13 | Pruebas automatizadas | RNF | 4:15 | 15 s |
| 14 | Cierre | — | 4:30 | 5 s |

Duración total: **4:35** (límite 4:45).

- Las escenas 8 y 9 usan **Swagger UI** (`http://localhost:8000/docs`), porque en `main` todavía
  no hay pantallas de revisión ni de notificaciones. Además, `/auth/me` le responde 403 a un
  Revisor, así que no puede entrar al frontend. La tarjeta lo dice: «Revisión vía API (pantalla
  en desarrollo)». En la página de Swagger solo se agranda la letra; las peticiones son las de
  Swagger, sin interceptar.
- La escena 12 muestra el estado real de HU11: el control «Descargar» y su selector de formato
  existen, pero `GET /products/catalog/export` no está implementado (responde 404) y la pantalla
  muestra «La descarga todavía no está disponible».
- El DOI de la demo es `10.1038/nature14539` («Deep learning», Nature 2015). Es un DOI real que
  no está en la base de la ECMC; Crossref completa los campos en vivo.

## Estructura

```
DEMO/
├── SIMAPCI-demo.mp4 / .srt   # video y subtítulos (resultado)
├── playwright.config.ts      # 1920×1080, video 'on', slowMo, un solo worker, orden por nombre
├── e2e/                      # 00-portada.spec.ts … 14-cierre.spec.ts
│   └── support/              # helpers: tarjetas, rótulos, cursor, Swagger y datos de la demo
├── scripts/                  # demo.mjs, build-video.mjs, capture-test-output.mjs y scripts de la base
├── assets/                   # card.html, terminal.html, overlay.js (cursor y rótulos), PDF de demo
└── build/                    # clips, marcas, salidas de pruebas y fotogramas (no se versiona)
```
