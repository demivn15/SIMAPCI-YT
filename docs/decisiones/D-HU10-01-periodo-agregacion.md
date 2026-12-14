# D-HU10-01 · Periodo de agregación de la evolución de la producción

| Campo | Valor |
|---|---|
| Tarea | T-HU10-01 (PGPCECMC-77): definir con el cliente el periodo de agregación (año o semestre) |
| Historia | HU10: evolución de la producción científica de la Escuela |
| Criterios afectados | CA28 (serie temporal de la producción). Si el backlog define otros criterios de HU10, se agregan aquí. |
| Responsable | Jhony Peñaherrera |
| Fecha del registro | 06/12/2026 |
| Estado | **Implementado; pendiente de confirmación formal del Decano** |

## 1. Decisión

1. **La evolución de la producción se agrega por año calendario** (año de publicación del
   producto). No se agrega por semestre.
2. **El periodo visible abarca todos los años de la producción publicada**, incluidas las
   obras de la trayectoria anterior a la Escuela. No se recorta en un año fijo (decisión D-17,
   que se aplica también al filtro de periodo del catálogo de HU06).
3. **El usuario elige un rango de años** (`year_from`, `year_to`). Si invierte el rango, el
   sistema lo corrige.
4. Para comparar etapas (por ejemplo, en la red de coautoría por periodos), los periodos son
   **rangos de años completos** (`AAAA-AAAA`), nunca fracciones de año.
5. En cada año, las citas son solo las **conocidas** (ver D-HU09-01). El dato
   `products_with_citations` indica sobre cuántas obras se calculan.

## 2. Por qué año y no semestre

El motivo determinante está en los datos: **SIMAPCI no guarda la fecha de publicación,
solo el año**.

- `Product.year` es un entero obligatorio (`app/models/product.py`). No existe un campo de
  mes ni de fecha de publicación.
- `Product.created_at` es la fecha en que el producto se **registró en SIMAPCI**, no la
  fecha de publicación. Usarla para un semestre atribuiría a 2026 una obra de 2015 importada
  hoy desde ORCID.
- Las fuentes externas (ORCID y el Excel consolidado) tampoco traen la fecha completa de
  forma consistente. Muchas obras solo tienen el año.

Además, la producción de la ECMC es de cientos de obras repartidas en muchos años. Al
dividirla por semestre, muchos periodos quedarían con cero o una obra, y la serie mostraría
un ruido que no aporta lectura.

## 3. Evidencia en el código

| Qué | Dónde |
|---|---|
| Serie por año, desglosada por cuartil SJR y con las citas conocidas | `app/services/metrics_service.py`, `timeline_points()` y `timeline()` |
| Endpoint de la serie (CA28) | `GET /api/v1/metrics/timeline` en `app/api/v1/metrics.py`, `get_timeline()` |
| Filtros de periodo `year_from` y `year_to`, con corrección del rango invertido | `app/services/metrics_service.py`, `MetricFilters.__post_init__()`, y `app/api/v1/metrics.py`, `metric_filters()` |
| Primer y último año de la producción para los selectores (D-17) | `app/services/metrics_service.py`, `filter_options()` (`year_min` y `year_max`) |
| D-17 en el catálogo público: periodo con los años de toda la producción | `app/services/catalog_service.py`, `catalog_year_range()`; `GET /api/v1/products/catalog/years`; `frontend/src/utils/catalogFilters.js`, `catalogYears()` (commit `4b732a7`) |
| Periodos por rangos de años para la red de coautoría (por defecto 2014-2018, 2019-2022 y 2023-2026) | `app/services/network_service.py`, `DEFAULT_PERIODS`, `parse_periods()` y `periods_network()`; `GET /api/v1/metrics/networks/periods` |
| El producto solo guarda el año | `app/models/product.py`, `year: Mapped[int]` |

En el código no aparece agregación por semestre: no hay referencias a «semestre» en
`app/` ni en `frontend/src/`.

## 4. Alternativas descartadas

| Alternativa | Por qué se descartó |
|---|---|
| **Semestre** | No se puede calcular sin la fecha de publicación (ver la sección 2). Requeriría agregar un campo nuevo, pedirlo en el registro manual y completarlo a mano para toda la producción histórica. |
| **Semestre usando `created_at`** | Mediría cuándo se cargó la obra en SIMAPCI, no cuándo se publicó. Sería un dato engañoso. |
| **Periodo académico de Yachay Tech** (por ejemplo, 2026-I) | Tiene el mismo problema que el semestre y además depende de un calendario institucional que cambia. |
| **Recortar la serie a partir de 2011** (año de creación de la universidad) | Ocultaría producción real de los profesores. Se corrigió con D-17. |
| **Selector año/semestre en la interfaz** | Ofrecería una opción que con los datos actuales siempre quedaría vacía o sería incorrecta. |

## 5. Impacto en los criterios de aceptación

- **CA28** (evolución de la producción en el tiempo): se cumple con una serie anual en
  `GET /metrics/timeline`, consumida por el dashboard público (`/inicio`, `PublicMetricsPage`).
  Los criterios que hablen de «periodo» deben leerse como **año o rango de años**.
- **CA30** (periodos sin publicaciones): los años sin obras dentro del periodo aparecen con
  total 0, sin huecos (`timeline_points()`). El periodo va del primer al último año con obras,
  o el que fija el filtro de años. Ver PR-HU10-01 (PGPCECMC-117).
- Si el cliente necesitara el semestre en el futuro, haría falta una historia nueva:
  agregar el campo `publication_date`, migrar los datos, adaptar ORCID y el registro manual,
  y agregar `granularity=year|semester` a `/metrics/timeline`.

## 6. Pendiente

- [ ] Confirmación formal del Decano de que la agregación anual satisface HU10.
- [ ] Confirmar con el equipo la lista completa de criterios de HU10 (en el código solo se
  referencia CA28).
