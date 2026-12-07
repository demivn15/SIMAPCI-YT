/**
 * Descarga de la información filtrada - HU11, T-HU11-01 (control y selector de formato) y
 * T-HU11-07 (integración con la vista filtrada y mensajes). Criterios CA31, CA32 y CA33.
 *
 * Descarga exactamente lo que muestra el catálogo con los filtros actuales (mismos parámetros que
 * el listado). Si la vista está vacía no se ofrece la descarga (no se entrega un archivo vacío) y
 * cualquier problema del servidor se informa con su mensaje.
 */
import { useState } from 'react';
import { Download } from 'lucide-react';
import { downloadCatalog, errorDetail } from '../../services/catalogService';

const DOWNLOAD_FORMATS = [
  { value: 'csv', label: 'CSV' },
  { value: 'xlsx', label: 'Excel' },
  { value: 'pdf', label: 'PDF' },
];

const formatLabel = (value) => DOWNLOAD_FORMATS.find((option) => option.value === value)?.label ?? value;

function saveFile(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

async function errorMessage(error) {
  const status = error?.response?.status;
  const detail = await errorDetail(error);
  if (!error?.response) return 'No hay conexión con el servidor. Inténtelo de nuevo.';
  if (status === 404) return detail ?? 'No hay productos que coincidan con los filtros; no se generó ningún archivo.';
  if (status === 413) return detail ?? 'La vista tiene demasiados productos para una descarga. Agregue filtros.';
  return detail ?? 'No se pudo generar el archivo. Inténtelo de nuevo en unos minutos.';
}

export default function CatalogDownload({ filters, total }) {
  const [format, setFormat] = useState('csv');
  const [state, setState] = useState({ status: 'idle' });
  const isEmpty = total === 0;
  const isBusy = state.status === 'loading';

  const download = async () => {
    if (isBusy || isEmpty) return;
    setState({ status: 'loading' });
    try {
      const { blob, filename } = await downloadCatalog(filters, format);
      if (!blob || blob.size === 0) throw new Error('empty');
      saveFile(blob, filename);
      setState({ status: 'done', message: `Se descargó el archivo ${formatLabel(format)} con ${total} productos.` });
    } catch (error) {
      setState({ status: 'error', message: error?.message === 'empty' ? 'El archivo llegó vacío; no se guardó. Inténtelo de nuevo.' : await errorMessage(error) });
    }
  };

  return (
    <div className="catalog-download" aria-label="Descargar la vista filtrada" role="group">
      <label htmlFor="catalog-download-format" className="catalog-download-label">
        Descargar como
      </label>
      <select
        id="catalog-download-format"
        className="field-input"
        value={format}
        onChange={(event) => setFormat(event.target.value)}
        disabled={isBusy}
      >
        {DOWNLOAD_FORMATS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <button type="button" className="btn btn-outline" onClick={download} aria-disabled={isBusy || isEmpty} disabled={isEmpty}>
        <Download size={16} aria-hidden="true" />
        {isBusy ? 'Generando…' : 'Descargar'}
      </button>
      {isEmpty && <p className="catalog-download-hint">No hay productos para descargar con estos filtros.</p>}
      {state.status === 'done' && (
        <p role="status" className="catalog-download-ok">
          {state.message}
        </p>
      )}
      {state.status === 'error' && (
        <p role="alert" className="field-error">
          {state.message}
        </p>
      )}
    </div>
  );
}
