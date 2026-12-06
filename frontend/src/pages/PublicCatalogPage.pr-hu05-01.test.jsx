/**
 * PR-HU05-01 (PGPCECMC-107), lado de la pantalla. Criterios CA13 y CA14.
 * Responsable: Camilo Vásquez (tester). Parte de T-HU05-06 (PGPCECMC-52).
 *
 * Procedimiento (Jira): acceder sin sesión al listado y abrir el detalle de un producto.
 * Resultado esperado (Jira): el listado y el detalle se muestran sin autenticación y sin datos
 * privados.
 *
 * Se monta la aplicación completa (rutas, AuthProvider y ProtectedRoute reales) como la abre un
 * visitante: /auth/me responde 401 porque no hay sesión. El backend se simula con respuestas con
 * la misma forma que GET /products/catalog. La parte del backend está en
 * tests/acceptance/test_pr_hu05_01.py.
 */
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';
import { api } from '../services/api';

vi.mock('../services/api', () => ({ api: { get: vi.fn(), post: vi.fn() } }));

// Productos tal como los devuelve el catálogo público (CatalogProductResponse)
const PUBLICACION = {
  id: 'p-1',
  school: 'ECMC',
  status: 'verificado',
  type: 'publicacion',
  title: 'Métodos espectrales para ecuaciones de reacción-difusión',
  authors: ['María García', 'Juan Pérez'],
  year: 2024,
  research_line: 'Computación científica',
  abstract: 'Se comparan esquemas espectrales para problemas de reacción-difusión.',
  doi: '10.1016/j.jcp.2024.112345',
  venue: 'Journal of Computational Physics',
  project_code: null,
  project_status: null,
  source: 'manual',
  created_at: '2026-11-20T10:00:00',
};
const PROYECTO = {
  ...PUBLICACION,
  id: 'p-2',
  type: 'proyecto',
  title: 'Modelos de optimización para redes eléctricas',
  authors: ['María García'],
  year: 2025,
  research_line: 'Ecuaciones diferenciales, análisis matemático, modelamiento y optimización',
  abstract: null,
  doi: null,
  venue: null,
  project_code: 'ECMC-2025-07',
  project_status: 'activo',
};
const OBRA_ORCID = {
  ...PUBLICACION,
  id: 'p-3',
  title: 'Redes neuronales para series de tiempo climáticas',
  authors: ['María García'],
  year: 2023,
  research_line: 'Inteligencia artificial',
  abstract: null,
  doi: '10.1007/s00521-023-55555-1',
  venue: 'Neural Computing and Applications',
  source: 'orcid',
};
const CATALOGO = [PROYECTO, PUBLICACION, OBRA_ORCID];

function noAutorizado() {
  return Object.assign(new Error('HTTP 401'), { response: { status: 401 } });
}

function noEncontrado() {
  return Object.assign(new Error('HTTP 404'), { response: { status: 404 } });
}

beforeEach(() => {
  vi.mocked(api.get).mockReset();
  vi.mocked(api.get).mockImplementation(async (ruta) => {
    if (ruta === '/auth/me') throw noAutorizado();
    if (ruta === '/products/catalog/professors') return { data: [] };
    if (ruta === '/products/catalog') return { data: { total: CATALOGO.length, items: CATALOGO } };
    const producto = CATALOGO.find((item) => ruta === `/products/catalog/${item.id}`);
    if (producto) return { data: producto };
    throw noEncontrado();
  });
});

/** Abre la aplicación en `ruta`, como un visitante que escribe la dirección en el navegador. */
function abrir(ruta) {
  window.history.pushState({}, '', ruta);
  const usuario = userEvent.setup();
  render(<App />);
  return usuario;
}

describe('PR-HU05-01 · acceso sin sesión (CA13)', () => {
  it('CP-01: un visitante sin sesión abre /produccion, ve el listado y no lo mandan al login', async () => {
    abrir('/produccion');

    expect(await screen.findByText('3 productos')).toBeInTheDocument();
    for (const producto of CATALOGO) {
      expect(screen.getByRole('link', { name: producto.title })).toBeInTheDocument();
    }
    expect(window.location.pathname).toBe('/produccion');
    expect(screen.queryByRole('heading', { name: /Iniciar sesión/i })).not.toBeInTheDocument();
  });
});

describe('PR-HU05-01 · detalle sin sesión y sin datos privados (CA14)', () => {
  it('CP-02: desde el listado abre una publicación y ve título, autores, tipo, año y DOI', async () => {
    const usuario = abrir('/produccion');

    await usuario.click(await screen.findByRole('link', { name: PUBLICACION.title }));

    const detalle = await screen.findByRole('article');
    expect(within(detalle).getByRole('heading', { level: 1, name: PUBLICACION.title })).toBeInTheDocument();
    expect(within(detalle).getByText('María García, Juan Pérez')).toBeInTheDocument();
    expect(within(detalle).getByText('Publicación científica')).toBeInTheDocument();
    expect(within(detalle).getByText('2024')).toBeInTheDocument();
    expect(within(detalle).getByRole('link', { name: /10\.1016\/j\.jcp\.2024\.112345/ })).toHaveAttribute(
      'href',
      'https://doi.org/10.1016/j.jcp.2024.112345',
    );
    expect(window.location.pathname).toBe('/produccion/p-1');
  });

  it('CP-03: el detalle de un proyecto muestra su código institucional como identificador', async () => {
    abrir('/produccion/p-2');

    const detalle = await screen.findByRole('article');
    expect(within(detalle).getByText('ECMC-2025-07')).toBeInTheDocument();
    expect(within(detalle).queryByText('DOI')).not.toBeInTheDocument();
  });

  it('CP-04: una obra importada desde ORCID se identifica con su fuente', async () => {
    abrir('/produccion/p-3');

    const detalle = await screen.findByRole('article');
    expect(within(detalle).getByText('Fuente: ORCID')).toBeInTheDocument();
    expect(within(detalle).getByText('Importado desde ORCID')).toBeInTheDocument();
  });

  it('CP-05: ni el listado ni el detalle muestran correos, usuarios ni responsables de la revisión', async () => {
    const usuario = abrir('/produccion');
    await screen.findByText('3 productos');
    const textoListado = document.body.textContent;

    await usuario.click(screen.getByRole('link', { name: PUBLICACION.title }));
    await screen.findByRole('article');
    const textoDetalle = document.body.textContent;

    for (const texto of [textoListado, textoDetalle]) {
      expect(texto).not.toMatch(/@yachaytech\.edu\.ec|Motivo|Revisado por|Profesor responsable/);
    }
  });

  it('CP-06: un producto no publicado (404) se muestra como no disponible, sin pedir sesión', async () => {
    abrir('/produccion/pendiente-123');

    expect(await screen.findByRole('heading', { name: 'Producto no disponible' })).toBeInTheDocument();
    expect(window.location.pathname).toBe('/produccion/pendiente-123');
  });
});
