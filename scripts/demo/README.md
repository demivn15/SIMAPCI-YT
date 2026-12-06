# Demo: catálogo con la producción real de la ECMC

Carga local de la base consolidada de la ECMC (corte 26/11/2026) en la base de datos de la
plataforma. El volcado está en `scripts/demo/data/base_datos_emcc_yachay_consolidado_26-11-2026.sql`
y se generó desde el Excel consolidado: **50 docentes** (Matemáticas, Computación y Desarrollo
Humano) y **1157 filas** de obras formales. Después de la carga, el catálogo (`/produccion`), los
filtros y las estadísticas (`/inicio`, `/docentes`) se calculan desde la base de datos, sin usar
el Excel.

No es la importación oficial de HU12. Las decisiones y sus límites están documentados al inicio
de `seed_ecmc_orcid.py`.

```bash
docker compose up -d mysql
alembic upgrade head                                   # incluye la migración 0008
python -m scripts.demo.seed_ecmc_orcid --dry-run       # resumen, sin escribir
python -m scripts.demo.seed_ecmc_orcid                 # carga la base consolidada
uvicorn app.main:app --reload                          # backend en :8000
cd frontend && npm run dev                             # http://localhost:5173/produccion
```

Resultado esperado: 50 docentes (7 sin obras formales) y 1015 obras; las 142 filas restantes
son la misma obra repetida en varios coautores de la Escuela y se consolidan en una sola.

Si ya tenías cargada la versión anterior, vuelve a correr la carga: completa el subtipo de obra,
la afiliación y los datos de la edición sin duplicar nada. Para empezar de cero:
`python -m scripts.demo.seed_ecmc_orcid --reset`.

Opciones: `--sql RUTA` (otro volcado con el mismo formato), `--departamentos "Matemáticas,Computación"`
y `--solo-yachay` (solo obras con afiliación Yachay confirmada).

## Campos de cada obra en la base de datos

| Dato del Excel | Dónde queda |
|---|---|
| Título, Año, DOI, Revista/Conferencia | `products.title`, `year`, `doi`, `venue` |
| Tipo (journal-article, book-chapter…) | `products.work_type` (subtipo de obra de relevancia) y `product_bibliometrics.contribution_type` (tipo original) |
| ISSN, Editorial, Volumen, Número, Páginas | `products.issn`, `publisher`, `volume`, `issue`, `pages` |
| Investigador y coautores de la Escuela | `products.owner_id` y `products.authors` |
| Afiliado Yachay, Afiliaciones del docente | `products.affiliation_type` y `product_bibliometrics.yachay_affiliation` |
| Departamento | `users.department` |
| Citas, Citas OpenAlex, Citas Crossref, FWCI | `product_bibliometrics.citations`, `citations_openalex`, `citations_crossref`, `fwci` |
| Cuartil SJR, SJR Score, H-Index Revista | `product_bibliometrics.sjr_quartile`, `sjr_score`, `scimago_h_index` |
| Acceso abierto, Tipo de colaboración | `product_bibliometrics.is_open_access`, `collaboration_type` |
| Instituciones y países participantes | `product_bibliometrics.institutions`, `countries` |
| Fuente de información, Fecha de consulta | `product_bibliometrics.data_source`, `retrieved_at` |

No se guardan (quedan en el Excel como respaldo de la revisión): posición del docente, autor de
correspondencia, total de autores, URL de acceso abierto, ID de SCImago, motivos y observaciones
de la revisión manual, e incidencias de calidad. La línea de investigación no viene en el Excel:
se asigna una provisional por palabras clave y el tipo de investigación queda vacío.

El registro manual (`/products/new`) pide los mismos datos de la obra, incluidos el cuartil SJR y
las citas; cuando el Revisor la verifica, suma en el catálogo y en las estadísticas igual que las
obras cargadas desde la base consolidada.
