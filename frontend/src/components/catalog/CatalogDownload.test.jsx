/**
 * Descarga de la vista filtrada - HU11, lado de la pantalla (T-HU11-01 y T-HU11-07).
 * PR-HU11-01 y PR-HU11-02: formato elegido, mismos filtros que el listado y mensajes de CA33.
 */
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import CatalogDownload from './CatalogDownload';
import { api } from '../../services/api';
import { downloadCatalog } from '../../services/catalogService';

vi.mock('../../services/api', () => ({ api: { get: vi.fn() } }));

const FILTROS = { q: '', type: 'publicacion', owner_id: '', year_from: '2022', year_to: '', research_line: 'Otra' };
const errorHttp = (status, detail) =>
  Object.assign(new Error(`HTTP ${status}`), {
    response: { status, data: new Blob([JSON.stringify({ detail })], { type: 'application/json' }) },
  });

beforeEach(() => {
  vi.mocked(api.get).mockReset();
  globalThis.URL.createObjectURL = vi.fn(() => 'blob:archivo');
  globalThis.URL.revokeObjectURL = vi.fn();
});
afterEach(() => vi.restoreAllMocks());

describe('CatalogDownload', () => {
  it('descarga en el formato elegido con los mismos filtros de la vista', async () => {
    vi.mocked(api.get).mockResolvedValue({
      data: new Blob(['%PDF-1.4'], { type: 'application/pdf' }),
      headers: { 'content-disposition': 'attachment; filename="produccion_ecmc_2026-12-06.pdf"' },
    });
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    const user = userEvent.setup();
    render(<CatalogDownload filters={FILTROS} total={12} />);

    await user.selectOptions(screen.getByLabelText('Descargar como'), 'PDF');
    await user.click(screen.getByRole('button', { name: /Descargar/ }));

    expect(api.get).toHaveBeenCalledWith('/products/catalog/export', {
      params: { format: 'pdf', type: 'publicacion', year_from: '2022', research_line: 'Otra' },
      responseType: 'blob',
    });
    expect(await screen.findByRole('status')).toHaveTextContent('Se descargó el archivo PDF con 12 productos.');
    expect(click).toHaveBeenCalledTimes(1);
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:archivo');
  });

  it('sin resultados no ofrece la descarga (no se entrega un archivo vacío)', () => {
    render(<CatalogDownload filters={FILTROS} total={0} />);
    expect(screen.getByRole('button', { name: /Descargar/ })).toBeDisabled();
    expect(screen.getByText('No hay productos para descargar con estos filtros.')).toBeInTheDocument();
  });

  it.each([
    [404, 'No hay productos que coincidan con los filtros; no se generó ningún archivo.'],
    [413, 'La vista tiene 6000 productos y el máximo por descarga es 5000. Agregue filtros para reducirla.'],
    [500, 'No se pudo generar el archivo. Inténtelo de nuevo en unos minutos.'],
  ])('muestra el mensaje del servidor ante un %i', async (status, detail) => {
    vi.mocked(api.get).mockRejectedValue(errorHttp(status, detail));
    const user = userEvent.setup();
    render(<CatalogDownload filters={FILTROS} total={3} />);

    await user.click(screen.getByRole('button', { name: /Descargar/ }));

    expect(await screen.findByRole('alert')).toHaveTextContent(detail);
    expect(URL.createObjectURL).not.toHaveBeenCalled();
  });

  it('un archivo que llega vacío no se guarda', async () => {
    vi.mocked(api.get).mockResolvedValue({ data: new Blob([]), headers: {} });
    const user = userEvent.setup();
    render(<CatalogDownload filters={FILTROS} total={3} />);

    await user.click(screen.getByRole('button', { name: /Descargar/ }));

    expect(await screen.findByRole('alert')).toHaveTextContent('El archivo llegó vacío; no se guardó.');
    expect(URL.createObjectURL).not.toHaveBeenCalled();
  });

  it('sin conexión lo dice', async () => {
    vi.mocked(api.get).mockRejectedValue(new Error('Network Error'));
    const user = userEvent.setup();
    render(<CatalogDownload filters={FILTROS} total={3} />);

    await user.click(screen.getByRole('button', { name: /Descargar/ }));

    expect(await screen.findByRole('alert')).toHaveTextContent('No hay conexión con el servidor.');
  });
});

describe('downloadCatalog', () => {
  it('usa el nombre que propone el servidor', async () => {
    vi.mocked(api.get).mockResolvedValue({
      data: new Blob(['a,b']),
      headers: { 'content-disposition': 'attachment; filename="produccion_ecmc_2026-12-06.csv"' },
    });
    const { filename } = await downloadCatalog({ type: 'proyecto' }, 'csv');
    expect(filename).toBe('produccion_ecmc_2026-12-06.csv');
  });
});
