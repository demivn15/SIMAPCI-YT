/**
 * Descarga del catálogo filtrado - T-HU11-01 (PGPCECMC-83). HU11.
 * Verifica que la petición use los filtros activos con la misma serialización de la URL, el
 * nombre del archivo, la liberación del ObjectURL y la clasificación de los errores.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from './api';
import {
  CATALOG_EXPORT_FORMATS,
  CATALOG_EXPORT_URL,
  CatalogExportError,
  catalogExportParams,
  defaultExportFilename,
  exportCatalog,
  exportErrorKind,
  filenameFromDisposition,
} from './catalogService';
import { EMPTY_FILTERS, toCatalogParams } from '../utils/catalogFilters';

vi.mock('./api', () => ({ api: { get: vi.fn() } }));

const FILTERS = {
  ...EMPTY_FILTERS,
  q: 'optimización',
  type: 'publicacion',
  owner_id: 'prof-1',
  year_from: '2020',
  year_to: '2024',
  research_line: 'Ciencia de datos',
};

const httpError = (status) => Object.assign(new Error(`HTTP ${status}`), { response: { status } });

describe('catalogExportParams', () => {
  it('usa los filtros activos con la misma serialización de la URL y agrega el formato', () => {
    const params = catalogExportParams(FILTERS, 'xlsx');
    const expected = toCatalogParams(FILTERS);
    expected.set('format', 'xlsx');
    expect(params.toString()).toBe(expected.toString());
    expect(Object.fromEntries(params)).toEqual({
      q: 'optimización',
      type: 'publicacion',
      owner_id: 'prof-1',
      year_from: '2020',
      year_to: '2024',
      research_line: 'Ciencia de datos',
      format: 'xlsx',
    });
  });

  it('omite los filtros vacíos y nunca envía la página: se descarga todo, no la página visible', () => {
    const params = catalogExportParams({ ...EMPTY_FILTERS, type: 'proyecto', page: 3 }, 'csv');
    expect(Object.fromEntries(params)).toEqual({ type: 'proyecto', format: 'csv' });
  });
});

describe('nombre del archivo', () => {
  it('lee filename y filename* de Content-Disposition', () => {
    expect(filenameFromDisposition('attachment; filename="simapci-produccion-20261206.csv"')).toBe(
      'simapci-produccion-20261206.csv',
    );
    expect(filenameFromDisposition("attachment; filename*=UTF-8''producci%C3%B3n%202026.pdf")).toBe(
      'producción 2026.pdf',
    );
    expect(filenameFromDisposition('attachment; filename=reporte.xlsx')).toBe('reporte.xlsx');
  });

  it('descarta rutas para que el servidor no elija la carpeta', () => {
    expect(filenameFromDisposition('attachment; filename="../../etc/simapci.csv"')).toBe('simapci.csv');
    expect(filenameFromDisposition('attachment; filename="C:\\temp\\simapci.csv"')).toBe('simapci.csv');
  });

  it('sin cabecera o sin nombre devuelve null', () => {
    expect(filenameFromDisposition(undefined)).toBeNull();
    expect(filenameFromDisposition('attachment')).toBeNull();
  });

  it('el nombre de respaldo sigue el contrato: simapci-produccion-AAAAMMDD.<ext>', () => {
    const date = new Date(2026, 11, 6);
    expect(CATALOG_EXPORT_FORMATS.map((f) => defaultExportFilename(f.value, date))).toEqual([
      'simapci-produccion-20261206.csv',
      'simapci-produccion-20261206.xlsx',
      'simapci-produccion-20261206.pdf',
    ]);
  });
});

describe('exportErrorKind', () => {
  it.each([
    [204, 'empty'],
    [404, 'unavailable'],
    [501, 'unavailable'],
    [413, 'too_large'],
    [422, 'invalid'],
    [500, 'failed'],
    [503, 'failed'],
    [null, 'failed'],
  ])('HTTP %s → %s', (status, kind) => {
    expect(exportErrorKind(status)).toBe(kind);
  });
});

describe('exportCatalog', () => {
  let createObjectURL;
  let revokeObjectURL;
  let click;

  beforeEach(() => {
    vi.mocked(api.get).mockReset();
    createObjectURL = vi.fn(() => 'blob:simapci/1');
    revokeObjectURL = vi.fn();
    Object.assign(URL, { createObjectURL, revokeObjectURL });
    click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  });

  afterEach(() => {
    click.mockRestore();
  });

  it('pide el archivo como blob, lo guarda con el nombre del servidor y libera el ObjectURL', async () => {
    const blob = new Blob(['type,title\n'], { type: 'text/csv' });
    vi.mocked(api.get).mockResolvedValue({
      status: 200,
      data: blob,
      headers: { 'content-disposition': 'attachment; filename="simapci-produccion-20261206.csv"' },
    });

    await expect(exportCatalog(FILTERS, 'csv')).resolves.toEqual({ filename: 'simapci-produccion-20261206.csv' });

    const [url, config] = vi.mocked(api.get).mock.calls[0];
    expect(url).toBe(CATALOG_EXPORT_URL);
    expect(config.responseType).toBe('blob');
    expect(config.params.toString()).toBe(catalogExportParams(FILTERS, 'csv').toString());
    expect(createObjectURL).toHaveBeenCalledWith(blob);
    const link = click.mock.contexts[0];
    expect(link.download).toBe('simapci-produccion-20261206.csv');
    expect(link.isConnected).toBe(false); // el enlace temporal no queda en la página
    await vi.waitFor(() => expect(revokeObjectURL).toHaveBeenCalledWith('blob:simapci/1'));
  });

  it('sin Content-Disposition usa el nombre de respaldo', async () => {
    vi.mocked(api.get).mockResolvedValue({ status: 200, data: new Blob(['%PDF']), headers: {} });
    const { filename } = await exportCatalog(EMPTY_FILTERS, 'pdf');
    expect(filename).toMatch(/^simapci-produccion-\d{8}\.pdf$/);
  });

  it('una respuesta 204 o un archivo vacío se informan como «sin resultados»', async () => {
    vi.mocked(api.get).mockResolvedValue({ status: 204, data: new Blob([]), headers: {} });
    await expect(exportCatalog(FILTERS, 'csv')).rejects.toMatchObject({ kind: 'empty' });
    expect(createObjectURL).not.toHaveBeenCalled();
  });

  it.each([
    [404, 'unavailable'],
    [501, 'unavailable'],
    [422, 'invalid'],
    [500, 'failed'],
    [503, 'failed'],
  ])('un error HTTP %s se clasifica como %s', async (status, kind) => {
    vi.mocked(api.get).mockRejectedValue(httpError(status));
    const error = await exportCatalog(FILTERS, 'csv').catch((e) => e);
    expect(error).toBeInstanceOf(CatalogExportError);
    expect(error).toMatchObject({ kind, status });
    expect(createObjectURL).not.toHaveBeenCalled();
  });

  it('sin conexión (sin respuesta) es un error de generación', async () => {
    vi.mocked(api.get).mockRejectedValue(new Error('Network Error'));
    await expect(exportCatalog(FILTERS, 'csv')).rejects.toMatchObject({ kind: 'failed', status: null });
  });
});
