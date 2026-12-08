# DEMO_SCRIPT.md — Guion de grabación del video demostrativo SIMAPCI‑YT

> **Qué es esto:** el guion turnkey para grabar el video DEMO (≤ 5 min, español) del sistema real,
> con correlación frontend ↔ backend visible. Cada acción del frontend indica el endpoint real que
> dispara, el método, el código de estado esperado y la evidencia de backend que debe quedar en
> pantalla. Las rutas y endpoints de este guion están verificados contra el código en `main`
> (fecha de preparación: 2026‑12‑08, HEAD `21bc288`).
>
> **Importante (honestidad):** este repositorio **no tiene** framework E2E (Playwright/Cypress) ni
> grabador de pantalla automatizable desde la terminal. La grabación la realiza una persona con un
> capturador de pantalla (p. ej. OBS) siguiendo este guion. Las pruebas automatizadas del frontend
> son **Vitest + happy‑dom con servicios simulados** (unit/integración), **no** son prueba de
> integración real con el backend; por eso la evidencia de integración FE↔BE del video sale del
> **navegador real contra el backend real** (pestaña Network), no de las pruebas. Ver
> `DEMO_TEST_RESULTS.md`.

---

## 0. Preparación del entorno (antes de grabar)

### 0.1 Servicios (tres terminales)

Desde la raíz del proyecto, con el venv activo (`venv\Scripts\activate`):

```bash
# 1) Base de datos + esquema + datos reales de la ECMC (corte 26/11/2026)
docker compose up -d mysql
alembic upgrade head
python -m scripts.demo.seed_ecmc_orcid            # 50 docentes, 1015 obras
python -m scripts.demo.completar_openalex         # citas/FWCI/colaboración (necesita internet)

# 2) Backend  → http://localhost:8000  (API en /api/v1, docs en /docs)
uvicorn app.main:app --reload

# 3) Frontend → http://localhost:5173
cd frontend && npm run dev
```

> Si no quieres cargar la base consolidada, puedes grabar con datos mínimos registrados a mano,
> pero el catálogo y las métricas (Sprint 2–3) lucen mejor con el seeder. El seeder es reversible
> (`--reset`) y no toca producción.

### 0.2 Cuentas de prueba (directorio LDAP simulado)

| Usuario | Clave | Rol | Para qué |
|---|---|---|---|
| `professor` | `professor` | Profesor | Registro de productos, notificaciones, catálogo |
| `fry` | `fry` | Decano (`dean`) | Todo lo de profesor **+** «Comparar docentes» (`/comparar`) |

### 0.3 Rutas del frontend usadas en el video

`/` (acceso) · `/inicio` (métricas) · `/produccion` (catálogo público) · `/docentes` (directorio) ·
`/comparar` (solo decano) · `/products/new` (registro) · `/notificaciones` (notificaciones).

### 0.4 Disposición de pantalla para la grabación

- **Panel izquierdo (principal):** navegador en el frontend, 1920×1080, zoom legible.
- **Panel derecho:** **DevTools → pestaña Network** del propio navegador (fuente de verdad de la
  correlación FE↔BE). Alternativa/complemento: la terminal de `uvicorn` mostrando los logs de
  acceso, y/o Swagger en `http://localhost:8000/docs`.
- Filtra Network por `Fetch/XHR` para que solo se vean las llamadas a la API.
- **Antes de grabar:** cierra pestañas y ventanas ajenas; no muestres el token JWT de la cookie,
  el `.env`, ni datos personales reales. La cookie de sesión es `HttpOnly`, así que no aparece en
  JS; evita exponerla en la pestaña Application.

---

## 1. Mapa frontend → backend (verificado en `main`)

| HU / Sprint | Acción en el frontend | Método + endpoint real | Estado esperado | Evidencia a mostrar |
|---|---|---|---|---|
| HU02 · S1 | Iniciar sesión | `POST /api/v1/auth/login` | `200` + `Set-Cookie` (HttpOnly) | Request/response + cookie puesta |
| HU02 · S1 | Cargar área privada | `GET /api/v1/auth/me` | `200` (perfil) | Response con el profesor |
| HU02 · S1 | Cerrar sesión | `POST /api/v1/auth/logout` | `200` | Luego `GET /me` → `401` |
| HU02 · S1 | Ruta protegida sin sesión | `GET /api/v1/auth/me` | `401` | Redirección a login en el front |
| HU03 · S1 | Autocompletar por DOI | `GET /api/v1/integrations/doi/{doi}` | `200` / `404` / `503` | Metadatos → formulario precargado |
| HU04 · S2 | Subir PDF del proyecto | `POST /api/v1/integrations/upload` | `200` (+ `extraction`) / `400` / `413` | Informe `completa`/`parcial`/`vacia` |
| HU07 · S2 | Verificar existencia al guardar | `GET /api/v1/products/exists?doi=…` | `200` `{exists:…}` | Match bloquea el guardado |
| HU03/07 · S2 | Guardar producto | `POST /api/v1/products` | `201` / `409` (duplicado) | Producto creado con estado «cargado» |
| HU05 · S2 | Listar catálogo público | `GET /api/v1/products/catalog?limit=&offset=` | `200` (lista + total) | Paginación y estado vacío |
| HU05 · S2 | Abrir detalle | `GET /api/v1/products/catalog/{id}` | `200` / `404` | Solo verificados son visibles |
| HU06 · S2 | Aplicar filtros combinados | `GET /api/v1/products/catalog?q=&type=&owner_id=&year_from=&year_to=&research_line=` | `200` | Chips + parámetros en la URL |
| HU08 · S2 | Abrir notificaciones | `GET /api/v1/notifications?only_unread=&limit=&offset=` | `200` (+ `unread_count`) | Contador de no leídas |
| HU08 · S2 | Marcar como leída | `PATCH /api/v1/notifications/{id}/read` | `200` | El contador baja |
| HU09/10 · S3 | Panel de métricas | `GET /api/v1/metrics/overview`, `/timeline`, `/professors`, `/collaboration`, `/networks/*` | `200` | Totales, gráfico de evolución |
| HU09/10 · S3 | Comparar docentes (decano) | `GET /api/v1/metrics/professors/{id}` | `200` | Vista `/comparar` solo para `dean` |
| HU11 · S3 | Descargar catálogo | `GET /api/v1/products/catalog/export?format=csv\|xlsx\|pdf` (+ filtros HU06) | `200` adjunto / `204` / `413` / `422` | Archivo `simapci-produccion-20261208.<ext>` |
| Formato proyecto · S3 | Campos cliente/obra/relevancia | `POST /api/v1/products` → detalle | `201` → `200` | Campos guardados y mostrados |

Códigos de estado de referencia (del README): login `401/403/409/502/503`; integración `400/404/503`;
upload `400/413`; export `204/413/422`.

---

## 2. Guion con tiempos (objetivo ≈ 270 s, máximo 300 s)

### 00:00–00:20 · Presentación del sistema
- **Pantalla:** `/inicio` con datos cargados (totales de la Escuela).
- **Narración:** «SIMAPCI‑YT gestiona la producción científica de la Escuela de Ciencias
  Matemáticas y Computacionales de Yachay Tech. En esta demostración recorremos las funcionalidades
  de los tres sprints, mostrando a la vez el frontend y lo que ocurre en el backend.»

### 00:20–01:00 · Sprint 1 — Autenticación y registro
1. **Login** (`professor`/`professor`): mostrar `POST /auth/login` → `200` + cookie `HttpOnly`;
   entra a `/inicio`. Mostrar `GET /auth/me` → `200`.
2. **Logout**: `POST /auth/logout` → `200`; intentar entrar a una ruta privada → `GET /auth/me`
   responde `401` y el front redirige al acceso.
3. **Registro por DOI** (volver a entrar): en `/products/new`, pegar un DOI válido → mostrar
   `GET /integrations/doi/{doi}` → `200` y cómo el formulario se autocompleta («Precargado»).
   - *Opcional, si es reproducible:* un DOI inexistente → `404`, o servicio caído → `503`, y cómo
     el formulario conserva lo escrito y avisa.
- **Narración:** credenciales institucionales, sesión por cookie segura, y autocompletado desde
  servicios externos (Crossref/OpenAlex) sin perder lo tecleado.

### 01:00–02:15 · Sprint 2 — Catálogo, validaciones y notificaciones
1. **HU04 — subir PDF** en `/products/new`: `POST /integrations/upload`.
   - PDF válido → `200` con informe `extraction` (`completa`/`parcial`); los campos se precargan.
   - Archivo no‑PDF → `400`; archivo demasiado grande → `413`. Recalcar que **el formulario no se
     pierde** tras el error.
2. **HU07 — verificación de existencia:** al pulsar «Guardar producto» con un DOI ya existente,
   `GET /products/exists` → `200 {exists:true}` **bloquea el guardado** e indica qué identificador
   coincidió. Sin DOI/código no hay nada que verificar y guarda con aviso (`POST /products` → `201`;
   duplicado → `409`).
3. **HU05 — catálogo público** (`/produccion`): `GET /products/catalog` → `200`; mostrar paginación
   y abrir un detalle (`GET /products/catalog/{id}` → `200`). Mencionar el estado vacío.
4. **HU06 — filtros combinados:** aplicar año + tipo + línea; ver los **chips activos** y cómo los
   parámetros quedan en la **URL** y en el query del `GET /products/catalog`.
5. **HU08 — notificaciones** (`/notificaciones`): `GET /notifications` → `200` con `unread_count`;
   aplicar «Solo sin leer»; «Marcar como leída» dispara `PATCH /notifications/{id}/read` → `200` y
   **el contador baja**.

### 02:15–03:20 · Sprint 3 — Métricas y exportación
1. **HU09/10 — métricas** (`/inicio`, y `/comparar` con la cuenta `fry`): mostrar `GET
   /metrics/overview`, `/timeline`, `/professors`. Presentar el **gráfico de evolución**; redimensionar
   la ventana para evidenciar el comportamiento responsive (variante móvil/escritorio). Explicar en
   una frase que los números salen de la base consolidada.
2. **HU11 — exportación** (`/produccion`): descargar en **CSV**, **XLSX** y **PDF** →
   `GET /products/catalog/export?format=…` → `200` adjunto con nombre
   `simapci-produccion-20261208.<ext>`. Si es factible, provocar `204` (filtro sin resultados) o
   `413` (volumen grande). Abrir brevemente el XLSX/PDF generado.
3. **Formato proyecto:** en el registro, mostrar los campos **cliente / obra / relevancia**; guardar
   y verlos reflejados en el detalle del producto.

### 03:20–04:30 · Evidencia técnica y pruebas
- Repasar 1–2 flujos end‑to‑end ya mostrados, enfatizando la **pestaña Network**: método, endpoint,
  código de estado y datos de respuesta, y cómo cada evento de backend corresponde a la acción.
- **Ejecutar las pruebas del frontend en vivo:** `cd frontend && npm test`. Mostrar el resumen final
  (conteo de *passed*). **Aclarar con honestidad** que son pruebas unitarias/de integración con
  servicios simulados (Vitest + happy‑dom); la integración real FE↔BE es la que se acaba de ver en
  el navegador. Ver `DEMO_TEST_RESULTS.md` para los números exactos.

### 04:30–04:50 · Cierre
- Vista rápida de la aplicación completa; resumen de lo implementado por sprint; pantalla de cierre
  profesional (nombre del sistema, equipo, Yachay Tech / ECMC).

---

## 3. Checklist de grabación y edición

- [ ] Servicios arriba y verificados (`/docs` responde, `/produccion` muestra datos).
- [ ] Network filtrado a `Fetch/XHR`; texto legible; sin ventanas ajenas.
- [ ] Sin tokens, `.env` ni datos personales reales en pantalla.
- [ ] Un flujo por HU, con su evidencia de backend visible.
- [ ] Narración/subtítulos en español; títulos de sección por sprint y HU.
- [ ] Zooms sobre las llamadas de Network para que se lean.
- [ ] Recortar esperas, navegación irrelevante y tomas fallidas.
- [ ] Duración final ≤ 300 s; export 1920×1080, 16:9, `.mp4` (H.264).
- [ ] Revisión final: audio/imagen OK, evidencia legible, los tres sprints presentes, nada
      fabricado, video reproducible.

> **Edición con ffmpeg (disponible en el equipo):** para concatenar tomas y añadir carátulas de
> sección puedes usar `ffmpeg`; no sustituye a un editor para zooms/transiciones finas, pero sirve
> para el ensamblado y los títulos. La narración por voz debe grabarla una persona (o un TTS con
> licencia); este entorno no genera voz.
