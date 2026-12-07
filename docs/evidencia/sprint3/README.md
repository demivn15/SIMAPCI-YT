# Evidencia del Sprint 3

## T-HU09-02 (PGPCECMC-72): dashboard responsivo (HU09 y HU10)

Capturas tomadas el 06/12/2026 con Playwright (Chromium) sobre `main` (`81c66be`), sin
cambios en el diseño.

**Datos.** Son los datos de demo del repositorio: el volcado de la base consolidada ECMC
(`scripts/demo/seed_ecmc_orcid.py`) con las citas completadas desde OpenAlex
(`scripts/demo/completar_openalex.py`). En total: 50 profesores (7 sin obras formales),
1015 productos `verificado`, 974 con citas conocidas, 9181 citas e índice h de la Escuela = 40.
Las rutas son públicas y no requieren sesión.

**Tamaños.** Escritorio a 1366×768, en página completa. Móvil a 390×844, con escala 2 y en
capturas del tamaño de la pantalla, porque en una captura de página completa la barra
inferior fija aparecería a mitad de página.

| Archivo | Ruta | Qué demuestra |
|---|---|---|
| `hu09-escritorio-inicio.png` | `/inicio` | Indicadores de la Escuela, evolución anual por cuartil y citas por año (HU10, CA28). |
| `hu09-escritorio-docentes.png` | `/docentes` | Obras, citas e índice h por profesor (CA25). Profesores sin citas conocidas aparecen con 0 citas e índice h 0, sin errores (CA27). |
| `hu09-movil-inicio-1-indicadores.png` | `/inicio` | Las tarjetas de indicadores se reacomodan en 2 columnas. |
| `hu09-movil-inicio-2-evolucion.png` | `/inicio` | El gráfico de evolución anual cabe en el ancho del móvil. |
| `hu09-movil-docentes-1-tabla.png` | `/docentes` | La tabla de profesores en móvil. |
| `hu09-movil-docentes-2-tabla-indice-h.png` | `/docentes` | La tabla se desliza en horizontal dentro de su contenedor, sin desbordar la página. Se ven citas e índice h (CA25). |
| `hu09-movil-ca27-profesor-sin-obras.png` | `/docentes/:id` | La ficha de un profesor sin obras verificadas muestra un aviso controlado, sin error (CA27). |

**Verificación de desborde.** En las 4 combinaciones (`/inicio` y `/docentes`, en
escritorio y en móvil), `document.documentElement.scrollWidth` es igual al ancho de la
ventana. El único elemento fuera de la pantalla es el menú lateral cerrado en móvil
(`aside.portal-sidebar`), que es lo esperado.

**Observaciones (sin corregir, fuera del alcance de la tarea):**
- El contenedor con scroll de la tabla (`.metrics-table-wrap`) no recibe foco con el
  teclado (no tiene `tabIndex`, `role` ni `aria-label`). En móvil se desliza con el dedo,
  pero con teclado no se puede desplazar.
- Un profesor sin ninguna obra verificada no aparece en `/docentes`: no se muestra en cero,
  sino que se omite (regla de `metrics_service.professors()`). Hay que confirmar que esto
  satisface el texto oficial de CA27.

**Cómo regenerarlas:** carga la demo según `scripts/demo/README.md`, levanta el backend
(`uvicorn`) y el frontend (`npm run dev`), y abre las rutas con esos tamaños de pantalla.
