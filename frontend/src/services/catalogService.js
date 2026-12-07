/**
 * Servicio del catálogo público - T-HU05-05 (PGPCECMC-51) y T-HU06-05 (PGPCECMC-57).
 */
import { toCatalogParams } from '../utils/catalogFilters';
import { api } from './api';

export const CATALOG_PAGE_SIZE = 10;

export async function listPublicProducts({
  filters = {},
  page = 1,
  pageSize = CATALOG_PAGE_SIZE,
} = {}) {
  const params = {
    limit: pageSize,
    offset: (page - 1) * pageSize,
  };
  for (const [key, value] of Object.entries(filters)) {
    if (value) params[key] = value;
  }

  const { data } = await api.get('/products/catalog', {
    params,
  });

  return {
    items: data.items,
    total: data.total,
    page,
    page_size: pageSize,
  };
}

/** Primer y último año con producción publicada, para el filtro de periodo (D-17). */
export async function getCatalogYearRange() {
  const { data } = await api.get('/products/catalog/years');
  return data;
}

export async function listCatalogProfessors() {
  const { data } = await api.get('/products/catalog/professors');
  return data;
}

/** Nombre del archivo que propone el servidor (Content-Disposition), o uno por defecto. */
function filenameFrom(headers, format) {
  const match = /filename="?([^";]+)"?/i.exec(headers?.['content-disposition'] ?? '');
  return match ? match[1] : `produccion_ecmc.${format}`;
}

/** Mensaje del servidor dentro de una respuesta de error que llegó como Blob (descargas). */
export async function errorDetail(error) {
  const data = error?.response?.data;
  try {
    const text = data instanceof Blob ? await data.text() : null;
    return text ? JSON.parse(text).detail ?? null : (data?.detail ?? null);
  } catch {
    return null;
  }
}

/**
 * Descarga la vista filtrada del catálogo en CSV, Excel o PDF - HU11 (CA31 a CA33).
 * Envía los mismos filtros que el listado (HU06). Devuelve { blob, filename }.
 */
export async function downloadCatalog(filters = {}, format = 'csv') {
  const params = { format };
  for (const [key, value] of Object.entries(filters)) {
    if (value) params[key] = value;
  }
  const response = await api.get('/products/catalog/export', { params, responseType: 'blob' });
  return { blob: response.data, filename: filenameFrom(response.headers, format) };
}

/** Si la persona con sesión puede cambiar la línea de una obra publicada: { editable, research_line }. */
export async function getResearchLinePermission(id) {
  const { data } = await api.get(`/products/${encodeURIComponent(id)}/research-line`);
  return data;
}

/** Cambia solo la línea de investigación de una obra publicada; devuelve la obra actualizada. */
export async function updateResearchLine(id, { researchLine, researchLineOther }) {
  const { data } = await api.patch(`/products/${encodeURIComponent(id)}/research-line`, {
    research_line: researchLine,
    research_line_other: researchLineOther || null,
  });
  return data;
}

/** Devuelve null si el producto no existe o no está publicado; propaga los demás errores. */
export async function getPublicProduct(id) {
  try {
    const { data } = await api.get(`/products/catalog/${encodeURIComponent(id)}`);
    return data;
  } catch (error) {
    if (error.response?.status === 404) return null;
    throw error;
  }
}

// --- Descarga de la información filtrada (HU11) -------------------------------------------
// T-HU11-01 (PGPCECMC-83). Contrato propuesto en docs/hu11-contrato-exportacion.md.

export const CATALOG_EXPORT_URL = '/products/catalog/export';

/** Formatos de HU11, en el orden del selector. `value` es el parámetro `format` del servicio. */
export const CATALOG_EXPORT_FORMATS = Object.freeze([
  { value: 'csv', label: 'CSV', extension: 'csv' },
  { value: 'xlsx', label: 'Excel (.xlsx)', extension: 'xlsx' },
  { value: 'pdf', label: 'PDF', extension: 'pdf' },
]);

/**
 * Parámetros de la descarga: los filtros activos serializados con la MISMA función que escribe
 * la URL de la página (toCatalogParams), más el formato. La página no se envía: se descarga
 * todo lo que coincide con los filtros, no solo la página visible (CA16).
 */
export function catalogExportParams(filters, format) {
  const params = toCatalogParams(filters);
  params.set('format', format);
  return params;
}

/** Nombre de respaldo, con el formato del contrato: simapci-produccion-AAAAMMDD.<ext>. */
export function defaultExportFilename(format, date = new Date()) {
  const extension = CATALOG_EXPORT_FORMATS.find((option) => option.value === format)?.extension ?? format;
  const stamp = [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map((part) => String(part).padStart(2, '0'))
    .join('');
  return `simapci-produccion-${stamp}.${extension}`;
}

/**
 * Nombre del archivo según Content-Disposition (`filename*=UTF-8''…` o `filename="…"`), o null.
 * Se quita cualquier ruta para que el servidor no pueda decidir dónde se guarda el archivo.
 */
export function filenameFromDisposition(header) {
  if (!header) return null;
  const encoded = /filename\*\s*=\s*UTF-8''([^;]+)/i.exec(header);
  const plain = /filename\s*=\s*"?([^";]+)"?/i.exec(header);
  const decode = (value) => {
    try {
      return decodeURIComponent(value);
    } catch {
      return null;
    }
  };
  const name = (encoded && decode(encoded[1].trim())) || plain?.[1].trim() || null;
  const safe = name?.split(/[\\/]/).pop().trim();
  return safe || null;
}

/** Error de descarga ya clasificado, para que la interfaz muestre su propio mensaje. */
export class CatalogExportError extends Error {
  constructor(kind, status = null) {
    super(`catalog export failed: ${kind}`);
    this.name = 'CatalogExportError';
    this.kind = kind;
    this.status = status;
  }
}

/**
 * Tipo de error según el código HTTP. Nunca se usa el texto que envía el backend.
 * - 204: sin resultados con esos filtros.
 * - 404 y 501: el servicio todavía no existe (mientras T-HU11-03 a T-HU11-07 no estén en main).
 * - 413: demasiados resultados para un archivo (propuesta para T-HU11-06).
 * - 422: filtros inválidos.
 * - Cualquier otro caso (500, 503, sin conexión): error al generar el archivo.
 */
export function exportErrorKind(status) {
  if (status === 204) return 'empty';
  if (status === 404 || status === 501) return 'unavailable';
  if (status === 413) return 'too_large';
  if (status === 422) return 'invalid';
  return 'failed';
}

function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.style.display = 'none';
  document.body.appendChild(link);
  try {
    link.click();
  } finally {
    link.remove();
    // Se libera en el siguiente ciclo: algunos navegadores todavía leen la URL tras el clic.
    setTimeout(() => URL.revokeObjectURL(url), 0);
  }
}

/**
 * Descarga el catálogo filtrado en el formato pedido y devuelve { filename }.
 * Lanza CatalogExportError con el tipo de error si el servicio no entrega un archivo.
 */
export async function exportCatalog(filters, format) {
  let response;
  try {
    response = await api.get(CATALOG_EXPORT_URL, {
      params: catalogExportParams(filters, format),
      responseType: 'blob',
    });
  } catch (error) {
    const status = error.response?.status ?? null;
    throw new CatalogExportError(exportErrorKind(status), status);
  }
  if (response.status === 204 || !response.data?.size) {
    throw new CatalogExportError('empty', response.status);
  }
  const filename =
    filenameFromDisposition(response.headers?.['content-disposition']) ?? defaultExportFilename(format);
  saveBlob(response.data, filename);
  return { filename };
}
