/**
 * Control de descarga del catálogo filtrado - T-HU11-01 (PGPCECMC-83). HU11.
 *
 * - Descarga lo que coincide con los filtros activos de la URL (los mismos del listado), en el
 *   formato elegido: CSV, Excel o PDF. El contenido lo arma el servicio (T-HU11-02 a T-HU11-07).
 * - El botón se deshabilita mientras se prepara el archivo y cuando el listado no tiene
 *   resultados (`disabled`), para no ofrecer un archivo vacío.
 * - Los mensajes son propios y en español: nunca se muestra el texto que envía el backend.
 */
import { useId, useState } from 'react';
import { Download } from 'lucide-react';
import { CATALOG_EXPORT_FORMATS, exportCatalog } from '../../services/catalogService';
import { toCatalogParams } from '../../utils/catalogFilters';

const EXPORT_MESSAGES = Object.freeze({
  empty: 'No hay productos para descargar con estos filtros.',
  unavailable: 'La descarga todavía no está disponible. Inténtelo más adelante.',
  too_large: 'Hay demasiados resultados para un solo archivo. Acote la búsqueda con los filtros.',
  invalid: 'Alguno de los filtros aplicados no es válido. Revíselos e inténtelo de nuevo.',
  failed: 'No se pudo generar el archivo. Inténtelo de nuevo en unos minutos.',
});

export default function CatalogDownload({ filters, disabled = false, download = exportCatalog }) {
  const ids = useId();
  const [format, setFormat] = useState(CATALOG_EXPORT_FORMATS[0].value);
  const [busy, setBusy] = useState(false);
  // El resultado se recuerda junto con los filtros con que se pidió: si cambian, el mensaje
  // anterior deja de mostrarse porque ya no describe lo que se ve.
  const [result, setResult] = useState(null);
  const filtersKey = toCatalogParams(filters).toString();
  const visibleResult = result?.filtersKey === filtersKey ? result : null;

  const handleDownload = async () => {
    setBusy(true);
    setResult(null);
    try {
      const { filename } = await download(filters, format);
      setResult({ filtersKey, kind: 'done', filename });
    } catch (error) {
      setResult({ filtersKey, kind: error?.kind in EXPORT_MESSAGES ? error.kind : 'failed' });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="catalog-download">
      <div className="catalog-download-controls">
        <label htmlFor={`${ids}-format`} className="field-label">
          Formato de descarga
        </label>
        <select
          id={`${ids}-format`}
          className="field-input"
          value={format}
          onChange={(event) => setFormat(event.target.value)}
          disabled={busy}
        >
          {CATALOG_EXPORT_FORMATS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="btn btn-primary"
          onClick={handleDownload}
          disabled={disabled || busy}
          aria-busy={busy}
        >
          <Download size={18} aria-hidden="true" />
          {busy ? 'Preparando…' : 'Descargar'}
        </button>
      </div>

      <div aria-live="polite">
        {visibleResult?.kind === 'done' && (
          <p className="catalog-download-done">Descarga lista: {visibleResult.filename}</p>
        )}
      </div>
      {visibleResult && visibleResult.kind !== 'done' && (
        <div
          className={`notice ${visibleResult.kind === 'unavailable' ? 'notice-warning' : 'notice-error'} catalog-download-notice`}
          role="alert"
        >
          {EXPORT_MESSAGES[visibleResult.kind]}
        </div>
      )}
    </div>
  );
}
