# HU11 · Contrato de la descarga del catálogo filtrado

| Campo | Valor |
|---|---|
| Historia | HU11: descargar la información filtrada (CSV, Excel y PDF) |
| Propuesto por | Jhony Peñaherrera (T-HU11-01, PGPCECMC-83, y T-HU11-02, PGPCECMC-84) |
| Para | Demian (generación de CSV, Excel y PDF: 85–87) y Alejandro (errores, volumen grande e integración: 88–89). Pruebas: Camilo (90). |
| Fecha | 06/12/2026 |
| Estado | **Propuesta para revisar con el equipo.** El frontend (83) y la consulta (84) ya siguen este contrato. |

## 1. Endpoint

```
GET /api/v1/products/catalog/export?format=csv|xlsx|pdf&q=&type=&owner_id=&year_from=&year_to=&research_line=
```

- **Es público**, sin sesión, igual que `GET /products/catalog`.
- **Los filtros y sus validaciones son los mismos que los del listado.** Se declaran con los
  tipos compartidos de `app/api/v1/products.py` que agregó la 84 (`CatalogQ`, `CatalogType`,
  `CatalogOwnerId`, `CatalogYear` y `CatalogResearchLine`) y se arman con `catalog_criteria(...)`.
  No se copian las validaciones. No se usa una subdependencia (`Depends`) porque, con los
  `dependency_overrides` de las pruebas, le sumaba ~2,5 ms a cada petición (ver el commit de la 84).
- `format` es obligatorio: `Literal["csv", "xlsx", "pdf"]`. Cualquier otro valor da 422.
- No hay `limit` ni `offset`: se descarga **todo** lo que coincide con los filtros, no solo
  la página visible (CA16).

## 2. Respuestas

| Código | Cuándo | Qué muestra el frontend |
|---|---|---|
| **200** | Archivo generado. | Descarga el archivo y muestra «Descarga lista: <nombre>». |
| **204** | **Ningún producto coincide con los filtros.** Se propone 204 (sin cuerpo) en lugar de 404. | «No hay productos para descargar con estos filtros.» |
| **404** | El endpoint no existe, mientras T-HU11-03 a T-HU11-07 no estén en `main`. | «La descarga todavía no está disponible. Inténtelo más adelante.» |
| **413** | Se superó el tope de filas (`CatalogExportTooLarge`, ver la sección 4). *Propuesta para T-HU11-06.* | «Hay demasiados resultados para un solo archivo. Acote la búsqueda con los filtros.» |
| **422** | Parámetros inválidos (validación automática). | «Alguno de los filtros aplicados no es válido…» |
| **500 / 503** | Error al generar el archivo. **No se envían trazas ni mensajes internos.** | «No se pudo generar el archivo. Inténtelo de nuevo en unos minutos.» |
| **501** | Opcional: el formato todavía no se implementó. | Igual que 404. |

> **Por qué 204 y no 404 para «sin resultados».** FastAPI responde 404 a cualquier ruta que no
> existe. Si 404 significara también «sin resultados», el frontend no podría distinguir
> «todavía no está implementado» de «sus filtros no coinciden con nada». Además, la
> interfaz ya deshabilita el botón cuando el listado tiene 0 resultados, así que el 204 solo
> aparece si el catálogo cambia entre la consulta y la descarga.

### Cabeceras del 200

| Formato | `Content-Type` |
|---|---|
| `csv` | `text/csv; charset=utf-8` (con BOM UTF-8 al inicio, para que Excel lea bien las tildes) |
| `xlsx` | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` |
| `pdf` | `application/pdf` |

```
Content-Disposition: attachment; filename="simapci-produccion-AAAAMMDD.<ext>"; filename*=UTF-8''simapci-produccion-AAAAMMDD.<ext>
```

La fecha es la de generación, en la zona horaria del servidor (America/Guayaquil).

### ⚠️ Requisito: exponer `Content-Disposition` por CORS

El frontend (`localhost:5173`) y la API (`localhost:8000`) están en orígenes distintos. Hoy
`app/main.py` configura `CORSMiddleware` **sin `expose_headers`**, así que el navegador oculta
`Content-Disposition` y el frontend no puede leer el nombre del archivo. Hay que agregar:

```python
app.add_middleware(
    CORSMiddleware,
    ...,
    expose_headers=["Content-Disposition"],
)
```

Mientras tanto, el frontend usa un nombre de respaldo con el mismo formato
(`defaultExportFilename()` en `frontend/src/services/catalogService.js`), así que la descarga
funciona igual, pero el nombre lo decide el cliente.

## 3. Contenido: las filas ya están listas (T-HU11-02)

`app/services/catalog_service.py` expone:

| Elemento | Para qué |
|---|---|
| `catalog_query(filters)` | La consulta filtrada, ordenada y sin paginar. Es la misma que usa el listado (solo `verificado`, los mismos filtros y el mismo orden: el más reciente primero). |
| `catalog_export_rows(db, filters)` | `list[dict]` con las filas planas, en el orden del listado. Si no hay coincidencias devuelve `[]`. |
| `EXPORT_COLUMNS` | Las columnas en orden fijo (ver abajo). |
| `MAX_EXPORT_ROWS` (10 000) y `CatalogExportTooLarge` | El tope de filas. Si se supera, se lanza la excepción en lugar de recortar en silencio. |

**Columnas, en este orden:**

| Clave | Encabezado sugerido | Nota |
|---|---|---|
| `type` | Tipo | `publicacion` o `proyecto` |
| `title` | Título | |
| `authors` | Autores | Unidos con «; » |
| `year` | Año | Entero |
| `research_line` | Línea de investigación | |
| `venue` | Revista o congreso | |
| `doi` | DOI | |
| `work_type` | Tipo de obra | |
| `issn` | ISSN | |
| `publisher` | Editorial | |
| `volume` | Volumen | |
| `issue` | Número | |
| `pages` | Páginas | |
| `research_type` | Tipo de investigación | |
| `affiliation_type` | Afiliación | |
| `project_code` | Código del proyecto | |
| `project_status` | Estado del proyecto | |
| `principal_investigator` | Investigador principal | |
| `end_year` | Año de fin | Entero |
| `citations` | Citas | Entero, o **vacío si se desconoce. Nunca 0** (D-HU09-01). |
| `funding_type` | Tipo de financiamiento | Texto del formulario (por ejemplo, «Cooperación interinstitucional»). D-27 |
| `funding_entity` | Entidad financiadora | |
| `start_date` | Fecha de inicio | `AAAA-MM-DD` |
| `end_date` | Fecha de fin | `AAAA-MM-DD` |
| `research_group` | Grupo de investigación | |
| `cine_field` | Campo CINE | |
| `in_network` | En red | «Sí» o «No» |
| `network_description` | Descripción de la red | |
| `intercultural_approach` | Enfoque intercultural | «Sí» o «No» |
| `intercultural_description` | Descripción del enfoque intercultural | |
| `members` | Integrantes | «Nombre (rol, institución)», unidos con «; » como los autores |

- Un dato que falta llega como `""`. Los enteros (`year`, `end_year` y `citations` cuando se
  conoce) llegan como `int`: en Excel deben quedar como números.
- **No incluyen** datos del dueño ni de la revisión (`owner_id`, `reviewed_by`,
  `reviewed_at`, `review_reason`), igual que `CatalogProductResponse`. No los agreguen.
- Si quieren mostrar etiquetas legibles (por ejemplo, «Publicación» en lugar de
  `publicacion`), háganlo al generar el archivo, sin cambiar las claves.

## 4. Esqueleto sugerido de la ruta

Es orientativo. La implementación y sus pruebas son de las tareas 85–89.

```python
@router.get("/catalog/export")
def export_catalog(
    format: Literal["csv", "xlsx", "pdf"] = Query(...),
    q: CatalogQ = None,                          # mismos tipos y validaciones que /catalog
    type: CatalogType = None,
    owner_id: CatalogOwnerId = None,
    year_from: CatalogYear = None,
    year_to: CatalogYear = None,
    research_line: CatalogResearchLine = None,
    db: Session = Depends(get_db),
):
    filters = catalog_criteria(q, type, owner_id, year_from, year_to, research_line)
    try:
        rows = catalog_export_rows(db, filters)
    except CatalogExportTooLarge as exc:                     # T-HU11-06
        raise HTTPException(status_code=413, detail=f"Más de {exc.limit} filas.") from exc
    if not rows:
        return Response(status_code=204)
    content, media_type, extension = render(format, rows, filters)   # T-HU11-03 a 05
    filename = f"simapci-produccion-{date.today():%Y%m%d}.{extension}"
    return Response(content, media_type=media_type, headers={
        "Content-Disposition": f'attachment; filename="{filename}"; filename*=UTF-8\'\'{filename}',
    })
```

- En el PDF, la plantilla debe incluir el título, la fecha y **los filtros aplicados**, para
  que el documento se explique solo.
- Para volúmenes grandes (T-HU11-06) se puede evaluar `StreamingResponse` para el CSV. Si se
  cambia `MAX_EXPORT_ROWS`, hay que avisar al frontend del nuevo mensaje.

## 5. Frontend (T-HU11-01, ya implementado)

- `frontend/src/components/catalog/CatalogDownload.jsx`: selector «Formato de descarga»
  (CSV, Excel (.xlsx), PDF) y botón «Descargar», junto al conteo de resultados de
  `/produccion`.
- `frontend/src/services/catalogService.js`: `exportCatalog(filters, format)` serializa los
  filtros con `toCatalogParams()`, la misma función que escribe la URL de la página, más
  `format`. Pide el archivo con `responseType: 'blob'`, lo guarda con el nombre de
  `Content-Disposition` y libera el `ObjectURL`.
- El botón se deshabilita mientras se prepara el archivo y cuando el listado tiene 0 resultados.

## 6. Pendiente de validar con el cliente

- **Markdown como formato.** El Chárter menciona Markdown, pero la HU11 pide CSV, Excel y PDF.
  **No se implementa** hasta que el cliente lo confirme.
- El tope de filas (10 000) y el código 413 se deben validar con el equipo en T-HU11-06.
