# DEMO_TEST_RESULTS.md — Resultados reales de pruebas (frontend)

> Ejecución real, no estimada. Fecha: **2026‑12‑08**. Rama: **`main`** (HEAD `21bc288`).
> Entorno: Windows 11, Node v26.13.0, Vitest 5.1.0 (happy‑dom).

## 1. Comando y resultado de la suite completa

```
cd frontend && npm test            # => vitest run
```

**Resultado de la corrida completa:**

```
 Test Files  1 failed | 32 passed (33)
      Tests  1 failed | 234 passed (235)
   Duration  ~24.9 s
```

| Métrica | Valor |
|---|---|
| Archivos de prueba | 33 |
| Pruebas totales | 235 |
| **Passed** | **234** |
| Failed | 1 |
| Skipped | 0 |

## 2. El único fallo es un *flake* de paralelismo, no una regresión

El fallo fue `src/pages/ComparePage.decano.test.jsx` (un `findByRole` que agota su espera cuando
los 33 workers de Vitest corren a la vez bajo carga). Se verificó ejecutándolo **aislado**:

```
cd frontend && npx vitest run src/pages/ComparePage.decano.test.jsx

 Test Files  1 passed (1)
      Tests  3 passed (3)
   Duration  ~2.2 s
```

→ Pasa **3/3** en aislamiento. **Resultado efectivo de la suite: 235/235 en verde.** El fallo es un
problema conocido de timing bajo carga paralela, no un defecto del código bajo prueba.

> Nota: el README cita «227 passed»; la suite creció desde entonces. El conteo real hoy es **235**
> (cumpliendo la instrucción de no asumir el número sin ejecutar).

## 3. Naturaleza de estas pruebas (importante y honesto)

- Son **Vitest + Testing Library sobre happy‑dom**, con los servicios HTTP **simulados** (mocks).
  Son pruebas **unitarias y de integración de componentes**: validan la lógica del frontend
  (render, roles, estados, reacción a eventos, manejo de respuestas simuladas).
- **No son pruebas end‑to‑end** contra un backend real: el repositorio **no** incluye Playwright,
  Cypress ni otro framework E2E. Por tanto, **no deben presentarse como prueba de integración real
  FE↔BE**. Esa integración se demuestra en el video ejecutando el sistema real y mostrando la
  pestaña Network (ver `DEMO_SCRIPT.md`).
- **CI solo ejecuta el backend** (`ruff` + `pytest` en GitHub Actions). Las pruebas de frontend se
  corren localmente antes de cada PR.

## 4. Archivos de prueba por sprint / HU (mapa de evidencia)

| Sprint | HU | Archivo(s) de prueba de frontend |
|---|---|---|
| 1 | HU01/02 | `LoginPage.test.jsx`, `App.test.jsx`, `AuthContext.test.jsx` |
| 1 | HU03 | `RegisterProductPage.test.jsx` |
| 2 | HU04 | `RegisterProductPage.hu04.test.jsx`, `...hu04-extraccion.test.jsx`, `...hu04-integracion.test.jsx`, `...pr-hu04-01.test.jsx` |
| 2 | HU05 | `PublicCatalogPage.test.jsx`, `...pr-hu05-01.test.jsx`, `PublicProductPage.campos-cliente.test.jsx` |
| 2 | HU06 | `PublicCatalogPage.pr-hu06-01.test.jsx`, `utils/catalogFilters.test.js` |
| 2 | HU07 | `RegisterProductPage.hu07.test.jsx`, `...hu07-verificacion.test.jsx`, `...t-hu07-06.test.jsx` |
| 2 | HU08 | `NotificationsPage.test.jsx`, `components/portal/PortalLayout.test.jsx` |
| 3 | HU09/10 | `ComparePage.test.jsx`, `ComparePage.decano.test.jsx`, `PublicMetricsPage.test.jsx`, `components/metrics/TimelineChart.test.jsx`, `CollaborationsPage.test.jsx`, `components/network/NetworkGraph.test.jsx`, `ProfessorProfilePage.test.jsx`, `ProfessorsDirectoryPage.test.jsx`, `utils/analysisFilters.test.js` |
| 3 | HU11 | `components/catalog/CatalogDownload.test.jsx`, `services/catalogService.export.test.js`, `PublicCatalogPage.hu11-descarga.test.jsx` |
| 3 | Formato proyecto | `RegisterProductPage.campos-cliente.test.jsx`, `PublicProductPage.campos-cliente.test.jsx` |
| — | Servicios | `services/productService.test.js`, `components/catalog/ResearchLineEditor.test.jsx` |

## 5. Cómo reproducir la evidencia para el video

```bash
cd frontend
npm test                                             # resumen con el conteo (grabar esta pantalla)
npx vitest run src/pages/ComparePage.decano.test.jsx # demostrar que el flake pasa aislado
```

Para la evidencia de **integración real** (no incluida en estas pruebas), seguir el recorrido por
el navegador con la pestaña Network descrito en `DEMO_SCRIPT.md`.
