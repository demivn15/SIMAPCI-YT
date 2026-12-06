/**
 * PR-HU06-01 (PGPCECMC-109), lado de la pantalla. Criterios CA16, CA17 y CA18.
 * Responsable: Camilo Vásquez (tester). Parte de T-HU06-06 (PGPCECMC-58).
 *
 * Procedimiento (Jira): combinar filtros de tipo, profesor y periodo, y probar una combinación sin
 * coincidencias.
 * Resultado esperado (Jira): los resultados cumplen todos los filtros y el caso vacío se informa
 * correctamente.
 *
 * Se monta la aplicación completa como la abre un visitante sin sesión. La API se simula aplicando
 * los filtros que recibe a un catálogo pequeño, igual que GET /products/catalog. La parte del
 * backend está en tests/acceptance/test_pr_hu06_01.py.
 */
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';
import { api } from '../services/api';

vi.mock('../services/api', () => ({ api: { get: vi.fn(), post: vi.fn() } }));

const PROFESORES = [
  { id: 'u-ana', full_name: 'Ana Torres' },
  { id: 'u-maria', full_name: 'María García' },
];

function producto(id, type, year, owner, title) {
  return {
    id,
    school: 'ECMC',
    status: 'verificado',
    type,
    title,
    authors: [PROFESORES.find((p) => p.id === owner).full_name],
    year,
    research_line: 'Computación científica',
    abstract: null,
    doi: type === 'publicacion' ? `10.5555/${id}` : null,
    venue: null,
    project_code: type === 'proyecto' ? `ECMC-${id}` : null,
    project_status: type === 'proyecto' ? 'activo' : null,
    source: 'manual',
    created_at: '2026-11-26T04:07:00',
    owner,
  };
}

// Ana Torres solo tiene publicaciones; María García tiene proyectos en varios años.
const CATALOGO = [
  producto('p-1', 'proyecto', 2023, 'u-maria', 'Proyecto de redes eléctricas 2023'),
  producto('p-2', 'proyecto', 2019, 'u-maria', 'Proyecto de optimización 2019'),
  producto('p-3', 'publicacion', 2019, 'u-maria', 'Artículo de María 2019'),
  producto('p-4', 'publicacion', 2018, 'u-ana', 'Artículo de Ana 2018'),
  producto('p-5', 'proyecto', 2014, 'u-maria', 'Proyecto de modelación 2014'),
];

/** Lo que haría el backend: combinar con «y» los filtros recibidos (RFL-01). */
function filtrar({ type, owner_id: owner, year_from: desde, year_to: hasta }) {
  return CATALOGO.filter(
    (item) =>
      (!type || item.type === type) &&
      (!owner || item.owner === owner) &&
      (!desde || item.year >= Number(desde)) &&
      (!hasta || item.year <= Number(hasta)),
  ).map((item) => {
    const publico = { ...item };
    delete publico.owner;
    return publico;
  });
}

const consultasDelListado = () =>
  vi.mocked(api.get).mock.calls.filter(([ruta]) => ruta === '/products/catalog').map(([, opciones]) => opciones.params);

beforeEach(() => {
  vi.mocked(api.get).mockReset();
  vi.mocked(api.get).mockImplementation(async (ruta, { params = {} } = {}) => {
    if (ruta === '/auth/me') throw Object.assign(new Error('HTTP 401'), { response: { status: 401 } });
    if (ruta === '/products/catalog/professors') return { data: PROFESORES };
    // La producción real de la ECMC tiene obras desde 1987 (volcado de ORCID/SCImago)
    if (ruta === '/products/catalog/years') return { data: { year_min: 1987, year_max: 2026 } };
    if (ruta === '/products/catalog') {
      const items = filtrar(params);
      return { data: { total: items.length, items: items.slice(params.offset, params.offset + params.limit) } };
    }
    throw Object.assign(new Error('HTTP 404'), { response: { status: 404 } });
  });
});

function abrir(ruta) {
  window.history.pushState({}, '', ruta);
  const usuario = userEvent.setup();
  render(<App />);
  return usuario;
}

const titulosEnPantalla = () =>
  screen.queryAllByRole('heading', { level: 3 }).map((titulo) => titulo.textContent);

describe('PR-HU06-01 · combinación de filtros (CA16, CA18)', () => {
  it('CP-10: tipo, profesor y periodo combinados muestran solo lo que cumple los tres y los filtros activos', async () => {
    const usuario = abrir('/produccion');
    await screen.findByText('5 productos');
    await screen.findByRole('option', { name: 'María García' });

    await usuario.selectOptions(screen.getByLabelText('Tipo de producto'), 'proyecto');
    await usuario.selectOptions(screen.getByLabelText('Profesor'), 'u-maria');
    await usuario.selectOptions(screen.getByLabelText('Desde el año'), '2016');
    await usuario.selectOptions(screen.getByLabelText('Hasta el año'), '2022');

    expect(await screen.findByText('1 producto')).toBeInTheDocument();
    expect(titulosEnPantalla()).toEqual(['Proyecto de optimización 2019']);
    expect(consultasDelListado().at(-1)).toMatchObject({
      type: 'proyecto',
      owner_id: 'u-maria',
      year_from: '2016',
      year_to: '2022',
      offset: 0,
    });
    for (const etiqueta of ['Tipo: Proyecto de investigación', 'Profesor: María García', 'Periodo: 2016 a 2022']) {
      expect(screen.getByRole('button', { name: `Quitar filtro ${etiqueta}` })).toBeInTheDocument();
    }
    expect(new URLSearchParams(window.location.search).get('owner_id')).toBe('u-maria');
  });
});

describe('PR-HU06-01 · combinación sin coincidencias (CA17, CA18)', () => {
  it('CP-11: «proyecto» + «Ana Torres» informa que no hay resultados y no muestra productos', async () => {
    abrir('/produccion?type=proyecto&owner_id=u-ana');

    expect(await screen.findByRole('heading', { name: 'Ningún producto coincide con estos filtros' })).toBeInTheDocument();
    expect(titulosEnPantalla()).toEqual([]);
    expect(screen.getByRole('button', { name: 'Quitar filtro Profesor: Ana Torres' })).toBeInTheDocument();
  });

  it('CP-12: «Limpiar filtros» vuelve al listado completo y quita los filtros de la dirección', async () => {
    const usuario = abrir('/produccion?type=proyecto&owner_id=u-ana');
    await screen.findByRole('heading', { name: 'Ningún producto coincide con estos filtros' });

    await usuario.click(screen.getAllByRole('button', { name: 'Limpiar filtros' })[0]);

    expect(await screen.findByText('5 productos')).toBeInTheDocument();
    await waitFor(() => expect(window.location.search).toBe(''));
    expect(titulosEnPantalla()).toHaveLength(5);
  });
});

describe('PR-HU06-01 · periodo de toda la producción (CA16, F-03)', () => {
  // DEFECTO D-17 corregido (T-HU06-05, PGPCECMC-57): los selectores de periodo empezaban en 2011
  // aunque la producción de la ECMC tiene obras desde 1987. Ahora toman el primer y el último año
  // del catálogo publicado (GET /products/catalog/years).
  it('CP-13: el periodo abarca toda la producción: «Desde el año» ofrece 2005 y 1987', async () => {
    abrir('/produccion');
    await screen.findByText('5 productos');

    const desde = screen.getByLabelText('Desde el año');
    expect(await within(desde).findByRole('option', { name: '1987' })).toBeInTheDocument();
    expect(within(desde).getByRole('option', { name: '2005' })).toBeInTheDocument();
    expect(within(desde).queryByRole('option', { name: '1986' })).not.toBeInTheDocument();
  });
});
