# DEMO_CAPTURES.md — Evidencia real capturada del sistema en vivo

> Capturas y GIFs tomados con el navegador real (Claude in Chrome) contra el sistema **en
> ejecución**: backend FastAPI en `:8000` (MySQL + LDAP simulado en Docker, base consolidada de la
> ECMC con **1171 obras verificadas**, enriquecida con OpenAlex) y frontend Vite en `:5173`.
> Fecha: **2026‑12‑08**. Cada acción del frontend se acompaña del/los endpoint(s) reales que
> disparó, con su método y código de estado leídos de la pestaña Network. **Nada de esto está
> simulado:** son llamadas HTTP reales al backend real.

> **Sobre el video:** `SIMAPCI-demo2.mp4` (~0.6 MB, ~54 s) es el **complemento** de la demo 1
> (`DEMO/SIMAPCI-demo.mp4`): muestra **solo las demostraciones que la demo 1 no incluye**, para no
> repetir lo ya grabado. Recorrido **silencioso** (no narrado), con carátulas de sección:
>   1. **HU11 — descarga funcionando** (CSV/XLSX/PDF, `200`); en la demo 1 aparecía «no disponible» (`404`).
>   2. **HU08 — pantalla de notificaciones** en el frontend; la demo 1 lo mostró vía Swagger (la pantalla no existía).
>   3. **Autenticación — cierre de sesión y ruta protegida** (`401`); la demo 1 solo hace el primer login.
>
> El resto de flujos (métricas, catálogo+filtros, registro con DOI, carga de PDF, comparar docentes)
> **ya están en la demo 1**, así que no se repiten aquí. Los binarios de respaldo que se citan abajo
> (6 GIFs, 16 capturas y los 3 exports de ejemplo, ~8.9 MB) **no están en el repo**: quedan en el
> disco local en `demo-video/DEMO_ASSETS/`.

---

## Sprint 1 — Autenticación y registro

**GIF:** `gifs/sprint1_login_logout.gif` · **Capturas:** `00`–`03`

| Acción en el frontend | Endpoint real | Estado | Resultado observado |
|---|---|---|---|
| Iniciar sesión (`professor`/`professor`) | `POST /api/v1/auth/login` | — (cookie HttpOnly) | Entra a `/dashboard` como «Hubert J. Farnsworth» |
| Cargar ruta protegida | `GET /api/v1/auth/me` | `200` | Perfil del profesor |
| Cerrar sesión | `POST /api/v1/auth/logout` | `200` | — |
| Entrar a `/dashboard` sin sesión | `GET /api/v1/auth/me` | **`401`** | Redirige a `/login` (acceso denegado) |

Secuencia de red capturada: `GET /auth/me 200` → `POST /auth/logout 200` → `GET /auth/me 401`.

---

## Sprint 2 — Catálogo, filtros, verificación y notificaciones

**GIFs:** `gifs/sprint2_catalogo_filtros_descarga.gif`, `gifs/sprint2_registro_notificaciones.gif`
**Capturas:** `04`–`10`

### HU05 / HU06 — Catálogo y filtros combinados
| Acción | Endpoint real | Estado |
|---|---|---|
| Abrir `/produccion` | `GET /products/catalog?limit=10&offset=0` | `200` (**1171 productos**) |
| Opciones de filtro | `GET /products/catalog/professors` · `GET /products/catalog/years` | `200` |
| Filtro tipo = Obra de relevancia | `GET /products/catalog?limit=10&offset=0&type=publicacion` | `200` |
| + línea = Inteligencia artificial | `GET /products/catalog?...&type=publicacion&research_line=Inteligencia+artificial` | `200` (**281 productos**) |

La URL refleja los filtros (`?type=publicacion&research_line=Inteligencia+artificial`) y aparecen los
chips «Tipo: Obra de relevancia ✕» y «Línea: Inteligencia artificial ✕». Paginación por `limit/offset`.

### HU11 — Descarga en los tres formatos (respeta los filtros)
| Formato | Endpoint real | Estado | Archivo generado |
|---|---|---|---|
| CSV | `GET /products/catalog/export?...&format=csv` | `200` | `simapci-produccion-20261208.csv` (80 KB) |
| Excel | `GET /products/catalog/export?...&format=xlsx` | `200` | `simapci-produccion-20261208.xlsx` (44 KB) |
| PDF | `GET /products/catalog/export?...&format=pdf` | `200` | `simapci-produccion-20261208.pdf` (65 KB) |

Los tres archivos reales están en `exports-ejemplo/`, con el nombre del contrato
`simapci-produccion-AAAAMMDD.<ext>`.

### HU03 / HU07 — Registro con DOI y verificación de existencia
| Acción | Endpoint real | Estado | Resultado |
|---|---|---|---|
| Autocompletar por DOI (`10.1038/nature14539`) | `GET /integrations/doi/10.1038%2Fnature14539` | `200` | «Coincidencia exitosa: Se precargaron 4 campos» (título, autores, año, Nature) |
| Guardar producto | `GET /products/exists?doi=10.1038%2Fnature14539` | `200` | Verificación de existencia (HU07) |
| Guardar producto | `POST /products` | **`201`** | «Producto registrado … estado cargado» |

### HU08 — Notificaciones
| Acción | Endpoint real | Estado | Resultado |
|---|---|---|---|
| Abrir `/notificaciones` | `GET /notifications?only_unread=false&limit=10&offset=0` | `200` | Tras el registro: **«Tienes 1 notificación sin leer»** → «Producto cargado exitosamente / Deep learning» |
| Marcar como leída | `PATCH /notifications/{id}/read` | `200` | Contador baja → **«Estás al día: no tienes notificaciones sin leer»** |

> El flujo HU08 se demostró de punta a punta: el registro de producto (POST /products 201) generó la
> notificación real, que luego se marcó como leída (PATCH 200). El `id` es un UUID real
> (`2dc72396-…`), no inventado.

---

## Sprint 3 — Métricas y exportación

**GIF:** `gifs/sprint3_metricas_evolucion.gif` · **Capturas:** `11`–`12`

| Acción | Endpoint real | Estado |
|---|---|---|
| Abrir `/inicio` (La Escuela en cifras) | `GET /metrics/filters` | `200` |
| Indicadores | `GET /metrics/overview` | `200` |
| Gráfico de evolución | `GET /metrics/timeline` | `200` |
| Colaboración | `GET /metrics/collaboration` | `200` |

**Indicadores reales mostrados** (con enriquecimiento OpenAlex): 1.171 publicaciones verificadas ·
42 profesores con producción · **9.260 citas** (de 1.029 obras con citas conocidas) · índice h de la
Escuela **40** · 52 % en revistas Q1/Q2 · 71 % con coautores de otros países.

**Gráfico «Publicaciones por año»** (2010–2027), barras apiladas por cuartil SJR (Q1–Q4 + Sin
cuartil), con el control «Desde 2010 / Toda la serie».

### Responsive del gráfico (PGPCECMC‑78) — nota honesta
El gráfico expone en vivo `data-variant="desktop"`, gobernado por `window.matchMedia('(max-width:
640px)')`: se confirmó por consola que `innerWidth=1528`, `matchesMobile=false`,
`chartVariant="desktop"`. **La lógica responsive está activa en el sistema real.** No se incluye una
captura "móvil" porque el capturador de Chrome renderiza a un ancho fijo (1528 px) y no respeta el
redimensionado de ventana; forzar `matchMedia` por JavaScript habría sido una captura artificial. La
variante **móvil** (el gráfico marca `data-variant="mobile"` al bajar de 640 px) queda verificada por
las pruebas unitarias `TimelineChart.test.jsx` (CP‑02 y CP‑03, 3/3 en verde). Para verla en el video
real, basta grabar con DevTools en modo dispositivo/estrecho.

---

### HU04 — Carga de PDF y extracción (añadido)
**GIF:** `gifs/sprint2_hu04_carga_pdf.gif` · **Captura:** `13`

| Acción | Endpoint real | Estado | Resultado |
|---|---|---|---|
| Subir `proyecto-demo.pdf` en el formulario de proyecto | `POST /integrations/upload` | `200` | «Se precargaron 6 campos desde el documento. Se identificaron los 6 campos» (extracción **completa**) |

Los campos se precargaron desde el PDF: título «Modelos de optimización para redes eléctricas
inteligentes», investigadores «María García, Luis Torres, Ana Paz», año y línea — todos marcados
«Precargado» y editables. No se guardó el producto (para no dejar otro registro de prueba).

### Comparar docentes — decano (añadido)
**GIF:** `gifs/sprint3_comparar_docentes_decano.gif` · **Capturas:** `14`, `15`

| Acción | Endpoint real | Estado | Resultado |
|---|---|---|---|
| Entrar como decano (`fry`/`fry`) | `POST /auth/login` | — | «Philip J. Fry — **Decano**»; aparece el menú exclusivo «Comparar docentes» |
| Listado de profesores | `GET /metrics/professors` | `200` | Buscador de profesores |
| Agregar Hugo Leiva | `GET /metrics/professors/{id}` | `200` | — |
| Agregar Israel Pineda | `GET /metrics/professors/{id}` | `200` | — |

Tabla «Indicadores lado a lado» con datos reales — **H. Leiva**: 102 obras · 1.309 citas · h 18 ·
Q1 18 · Q2 23 · Q3 19 — vs **I. Pineda**: 41 obras · 246 citas · h 7 · Q1 5 · Q2 3 · Q3 2. Los ids
de ambos profesores viajan en la URL (`/comparar?ids=…,…`).

> **Nota de configuración (revertida):** el rol decano se activa con `LDAP_DEAN_GROUP_CN` (por
> defecto `None`: «sin valor, nadie entra como decano»). El `.env` del proyecto no lo define, así
> que `fry` daba `401`. Para esta captura se añadió temporalmente `LDAP_DEAN_GROUP_CN=ship_crew`
> (el valor que documenta el README) y se reinició el backend; **terminada la captura, el `.env` se
> restauró a sus 31 líneas originales y el backend se reinició con la config original.** Para grabar
> este flujo en tu video, añade esa línea al `.env` y reinicia el backend.

---

## Lo que no se capturó aquí (y por qué)
- **Estados 204/413/422 de exportación:** se demostró `200` en los tres formatos; los límites
  (vacío/volumen/formato inválido) están cubiertos por las pruebas de backend.
