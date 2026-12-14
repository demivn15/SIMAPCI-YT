# D-HU09-01 · Fuente de las citas y cálculo del índice h

| Campo | Valor |
|---|---|
| Tarea | T-HU09-01 (PGPCECMC-71): definir con el cliente la fuente de datos de las citas y del índice h |
| Historia | HU09: métricas de producción por profesor |
| Criterios afectados | CA25, CA26, CA27 (y CA28 de HU10, que usa las mismas citas) |
| Responsable | Jhony Peñaherrera |
| Fecha del registro | 06/12/2026 |
| Estado | **Implementado; pendiente de confirmación formal del Decano** |

## 1. Decisión

1. **Fuente de las citas: OpenAlex** (`cited_by_count`), consultada por el identificador
   OpenAlex de la obra o, si no lo tiene, por su DOI. Crossref se guarda como dato de
   respaldo, pero el valor que usa el sistema es el de OpenAlex.
2. **Las citas que se desconocen se guardan como `NULL`, nunca como 0.** Un 0 afirma que
   nadie citó la obra, mientras que `NULL` dice que no se sabe. Las citas desconocidas no
   suman en los totales ni cuentan en el índice h.
3. **El índice h del profesor lo calcula SIMAPCI** con la definición estándar: el mayor `h`
   tal que `h` obras del profesor tienen al menos `h` citas cada una. No se importa de
   Scopus, Web of Science ni Google Scholar.
4. **Solo cuenta la producción del catálogo consolidado** (estado `verificado`). Lo
   `cargado` o `rechazado` no suma.
5. **Una obra se acredita a todos los profesores de la Escuela que figuran como autores**,
   no solo al dueño del registro.
6. **Los productos registrados a mano** conservan las citas que escribió el profesor
   (fuente «Registro manual del profesor»). El proceso de OpenAlex no las sobrescribe.

> **Atención: no confundir los dos índices h.** `product_bibliometrics.scimago_h_index` es el
> índice h de la **revista** (dato de SCImago). No es el índice h del profesor ni se usa para
> calcularlo. El índice h del profesor se calcula solo a partir de las citas de sus obras.

## 2. Evidencia en el código

| Qué | Dónde |
|---|---|
| Tabla de indicadores: `citations` (el valor que usa el sistema), `citations_openalex`, `citations_crossref`, `scimago_h_index`, `data_source` y `retrieved_at` | `app/models/product_bibliometrics.py`, clase `ProductBibliometrics` |
| Restricción `citations IS NULL OR citations >= 0` (admite `NULL`, no admite negativos) | `app/models/product_bibliometrics.py`, `__table_args__` |
| Cálculo del índice h, que ignora los `None` | `app/services/metrics_service.py`, `h_index()` |
| Índice h y citas por profesor; los `None` no suman | `app/services/metrics_service.py`, `professor_summary()` |
| Totales de la Escuela: `citations_total`, `products_with_citations` y `h_index` | `app/services/metrics_service.py`, `overview()` |
| Solo cuenta lo `verificado` (`CATALOG_STATUS`) | `app/services/metrics_service.py`, `load_works()` |
| Obtención de las citas desde OpenAlex (`citations` = `citations_openalex` = `cited_by_count`; `data_source` = «OpenAlex») | `scripts/demo/completar_openalex.py`, `metrics_from_work()` y `complete()` (commit `d806162`) |
| Carga inicial: un 0 sin identificador OpenAlex se guarda como `NULL` | `scripts/demo/seed_ecmc_orcid.py`, `bibliometrics_from_row()` |
| Citas del registro manual con `data_source = "Registro manual del profesor"` | `app/services/product_service.py`, `_manual_bibliometrics()` y `MANUAL_METRICS_SOURCE` |
| Consulta de metadatos por DOI con Crossref y respaldo en OpenAlex | `app/integrations/crossref.py`, `app/integrations/openalex.py` y `app/integrations/base.py` (commit `fca3268`, PGPCECMC-33) |
| Endpoints que exponen el resultado | `GET /api/v1/metrics/overview`, `/metrics/professors` y `/metrics/professors/{id}` en `app/api/v1/metrics.py` |

**Origen del cambio.** El hallazgo H-01 de la auditoría del 06/12/2026 detectó que el Excel
consolidado no traía citas, así que el dashboard mostraba citas e índice h en cero. El
script `completar_openalex.py` corrige eso consultando OpenAlex.

## 3. Alternativas descartadas

| Alternativa | Por qué se descartó |
|---|---|
| **Scopus o Web of Science** | Requieren licencia institucional y una API con clave. No hay acceso garantizado para el sistema y sus condiciones de uso limitan mostrar los datos públicamente. |
| **Google Scholar** | No tiene API oficial, y extraer los datos de la web incumple sus condiciones de uso. Además, su cobertura no se puede auditar. |
| **Crossref como fuente principal** | Su conteo (`is-referenced-by-count`) solo incluye citas entre miembros de Crossref y suele quedar por debajo de OpenAlex. Se guarda como respaldo en `citations_crossref`. |
| **Importar el índice h del profesor desde un perfil externo** | Cada fuente da un valor distinto y no se sabría qué obras lo componen. Calcularlo en SIMAPCI hace que el índice coincida con las obras verificadas que muestra el sistema (CA26). |
| **Usar `scimago_h_index`** | Mide la revista, no al profesor. |
| **Tratar las citas desconocidas como 0** | Bajaría artificialmente el índice h y afirmaría algo falso («nadie la citó»). |

## 4. Impacto en los criterios de aceptación

- **CA25** (publicaciones, citas e índice h por profesor): se cumple con `GET /metrics/professors`.
  Las citas son las conocidas, y `products_with_citations` indica sobre cuántas obras se
  calculan.
- **CA26** (índice h con la definición estándar): se cumple con `metrics_service.h_index()`.
- **CA27** (un profesor sin datos aparece sin errores y sin datos inventados): un profesor
  con obras pero sin citas conocidas aparece con citas 0 e índice h 0. Un profesor sin obras
  verificadas aparece en la lista con obras, citas e índice h en 0, sin periodo ni línea y sin
  enlace a una ficha; su perfil responde 404 con un mensaje claro. Ver la evidencia de T-HU09-02
  (PGPCECMC-72) y PR-HU09-02 (PGPCECMC-116), cuyo resultado esperado pide que aparezca en cero
  (cambio del 13/12/2026; antes no aparecía en la lista).
- **CA28** (evolución de HU10): la serie anual usa las mismas citas conocidas. Ver D-HU10-01.

## 5. Limitaciones que conviene comunicar

- Las citas son las de OpenAlex y **pueden diferir de Scopus o Web of Science**. La interfaz
  debe decir «citas según OpenAlex».
- Las citas cambian con el tiempo. `retrieved_at` guarda la fecha de la consulta y
  `overview()` la expone como `data_as_of`. Hoy la actualización es un script manual
  (`completar_openalex.py`), no un proceso programado.
- Las obras sin identificador OpenAlex ni DOI quedan con citas desconocidas.

## 6. Pendiente

- [ ] Confirmación formal del Decano: fuente OpenAlex, índice h calculado por SIMAPCI y regla
  de «citas desconocidas = `NULL`».
- [ ] Definir con quien corresponda la frecuencia de actualización de las citas.
