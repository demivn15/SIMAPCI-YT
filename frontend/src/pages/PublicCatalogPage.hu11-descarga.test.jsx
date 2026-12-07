/**
 * Descarga en el catálogo público - T-HU11-01 (PGPCECMC-83). HU11.
 * El control usa los filtros activos de la URL (los mismos del listado) y se deshabilita
 * cuando el listado no tiene resultados.
 */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../services/api';
import { SAMPLE_PRODUCTS } from '../data/catalogSample';
import { CATALOG_EXPORT_URL } from '../services/catalogService';
import PublicCatalogPage from './PublicCatalogPage';

vi.mock('../services/api', () => ({ api: { get: vi.fn() } }));

const products = SAMPLE_PRODUCTS.filter((product) => product.status === 'verificado').map((product) => {
  const publicProduct = { ...product };
  delete publicProduct.owner;
  return publicProduct;
});

function mockApi({ total = products.length, exportStatus = 404 } = {}) {
  vi.mocked(api.get).mockImplementation(async (path) => {
    if (path === '/products/catalog/professors') return { data: [] };
    if (path === '/products/catalog/years') return { data: { year_min: 2011, year_max: 2026 } };
    if (path === '/products/catalog') return { data: { total, items: total ? products.slice(0, 10) : [] } };
    if (path === CATALOG_EXPORT_URL) {
      throw Object.assign(new Error(`HTTP ${exportStatus}`), { response: { status: exportStatus } });
    }
    throw new Error(`ruta no simulada: ${path}`);
  });
}

function renderAt(path) {
  const user = userEvent.setup();
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/produccion" element={<PublicCatalogPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return user;
}

const exportCalls = () => vi.mocked(api.get).mock.calls.filter(([path]) => path === CATALOG_EXPORT_URL);

beforeEach(() => {
  vi.mocked(api.get).mockReset();
});

describe('descarga de la información filtrada (HU11)', () => {
  it('pide la descarga con los filtros activos de la URL y el formato elegido, sin la página', async () => {
    mockApi();
    const user = renderAt('/produccion?q=redes&type=publicacion&year_from=2020&year_to=2024&page=2');
    const button = await screen.findByRole('button', { name: /descargar/i });
    await vi.waitFor(() => expect(button).toBeEnabled());

    await user.selectOptions(screen.getByLabelText('Formato de descarga'), 'pdf');
    await user.click(button);

    await vi.waitFor(() => expect(exportCalls()).toHaveLength(1));
    const [, config] = exportCalls()[0];
    expect(config.responseType).toBe('blob');
    expect(config.params.toString()).toBe('q=redes&type=publicacion&year_from=2020&year_to=2024&format=pdf');
  });

  it('mientras el servicio no exista (404) avisa que la descarga aún no está disponible', async () => {
    mockApi({ exportStatus: 404 });
    const user = renderAt('/produccion');
    const button = await screen.findByRole('button', { name: /descargar/i });
    await vi.waitFor(() => expect(button).toBeEnabled());
    await user.click(button);
    expect(await screen.findByRole('alert')).toHaveTextContent('La descarga todavía no está disponible.');
  });

  it('un error de generación (500) muestra el mensaje propio, no el del servidor', async () => {
    mockApi({ exportStatus: 500 });
    const user = renderAt('/produccion');
    const button = await screen.findByRole('button', { name: /descargar/i });
    await vi.waitFor(() => expect(button).toBeEnabled());
    await user.click(button);
    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo generar el archivo.');
  });

  it('sin resultados el botón queda deshabilitado y no se pide nada', async () => {
    mockApi({ total: 0 });
    renderAt('/produccion?q=nada');
    expect(await screen.findByText('Ningún producto coincide con estos filtros')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /descargar/i })).toBeDisabled();
    expect(exportCalls()).toHaveLength(0);
  });
});
