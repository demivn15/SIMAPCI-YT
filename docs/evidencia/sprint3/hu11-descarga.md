# T-HU11-01 (PGPCECMC-83): control de descarga y selector de formato

Capturas tomadas el 06/12/2026 con Playwright (Chromium) en `/produccion`, filtrado por
«Tipo: Obra de relevancia» y «Periodo: 2020 a 2024» (466 productos de la demo ECMC). El
backend corresponde a `main`, que **todavía no tiene** `GET /products/catalog/export`, así
que al pulsar «Descargar» se ve el aviso de servicio no disponible (404). Ese es el estado
esperado hasta que se integren las tareas 85–89.

| Archivo | Qué demuestra |
|---|---|
| `hu11-escritorio-control-descarga.png` | Selector «Formato de descarga» con «Excel (.xlsx)» elegido y foco visible, junto al botón «Descargar», a la altura del conteo de resultados (1366×768). |
| `hu11-escritorio-aviso-no-disponible.png` | Tras pulsar «Descargar», un mensaje propio en español, sin el texto del backend. |
| `hu11-escritorio-sin-resultados.png` | Sin resultados, el botón «Descargar» queda deshabilitado. |
| `hu11-movil-control-descarga.png` | En móvil (390×844), el selector ocupa el ancho disponible y el botón queda a su lado. |
| `hu11-movil-aviso-no-disponible.png` | En móvil, el aviso ocupa todo el ancho, sin desbordes. |

**Verificado en el navegador:**
- La petición fue
  `GET /api/v1/products/catalog/export?type=publicacion&year_from=2020&year_to=2024&format=xlsx`.
  Lleva exactamente los filtros de la URL, más el formato y sin la página.
- `scrollWidth - clientWidth = 0` en escritorio y en móvil.
- El botón está deshabilitado con 0 resultados.
