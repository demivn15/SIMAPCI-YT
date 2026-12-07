/**
 * Control «Descargar» y selector de formato - T-HU11-01 (PGPCECMC-83). HU11.
 */
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import CatalogDownload from './CatalogDownload';
import { CatalogExportError } from '../../services/catalogService';
import { EMPTY_FILTERS } from '../../utils/catalogFilters';

const FILTERS = { ...EMPTY_FILTERS, type: 'publicacion', year_from: '2020' };

function renderControl(props = {}) {
  const download = props.download ?? vi.fn().mockResolvedValue({ filename: 'simapci-produccion-20261206.csv' });
  const view = render(<CatalogDownload filters={FILTERS} download={download} {...props} />);
  return { download, ...view };
}

describe('CatalogDownload', () => {
  it('el selector tiene etiqueta y ofrece CSV, Excel y PDF, con CSV por defecto', () => {
    renderControl();
    const selector = screen.getByLabelText('Formato de descarga');
    expect(selector).toHaveValue('csv');
    expect([...selector.options].map((option) => [option.value, option.text])).toEqual([
      ['csv', 'CSV'],
      ['xlsx', 'Excel (.xlsx)'],
      ['pdf', 'PDF'],
    ]);
  });

  it('descarga con los filtros recibidos y el formato elegido', async () => {
    const user = userEvent.setup();
    const { download } = renderControl();
    await user.selectOptions(screen.getByLabelText('Formato de descarga'), 'xlsx');
    await user.click(screen.getByRole('button', { name: /descargar/i }));
    expect(download).toHaveBeenCalledWith(FILTERS, 'xlsx');
    expect(await screen.findByText('Descarga lista: simapci-produccion-20261206.csv')).toBeInTheDocument();
  });

  it('se usa con el teclado: Tab llega al selector y al botón, y Enter descarga', async () => {
    const user = userEvent.setup();
    const { download } = renderControl();
    await user.tab();
    expect(screen.getByLabelText('Formato de descarga')).toHaveFocus();
    await user.tab();
    expect(screen.getByRole('button', { name: /descargar/i })).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(download).toHaveBeenCalledWith(FILTERS, 'csv');
  });

  it('se deshabilita cuando el listado no tiene resultados', () => {
    renderControl({ disabled: true });
    expect(screen.getByRole('button', { name: /descargar/i })).toBeDisabled();
  });

  it('se deshabilita mientras prepara el archivo', async () => {
    const user = userEvent.setup();
    let finish;
    const download = vi.fn(() => new Promise((resolve) => (finish = resolve)));
    renderControl({ download });
    await user.click(screen.getByRole('button', { name: /descargar/i }));
    const button = screen.getByRole('button', { name: /preparando/i });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute('aria-busy', 'true');
    expect(screen.getByLabelText('Formato de descarga')).toBeDisabled();
    finish({ filename: 'a.csv' });
    expect(await screen.findByRole('button', { name: /descargar/i })).toBeEnabled();
  });

  it.each([
    ['empty', 'No hay productos para descargar con estos filtros.'],
    ['unavailable', 'La descarga todavía no está disponible. Inténtelo más adelante.'],
    ['too_large', 'Hay demasiados resultados para un solo archivo. Acote la búsqueda con los filtros.'],
    ['invalid', 'Alguno de los filtros aplicados no es válido. Revíselos e inténtelo de nuevo.'],
    ['failed', 'No se pudo generar el archivo. Inténtelo de nuevo en unos minutos.'],
  ])('error «%s»: muestra su mensaje en español', async (kind, message) => {
    const user = userEvent.setup();
    renderControl({ download: vi.fn().mockRejectedValue(new CatalogExportError(kind, 500)) });
    await user.click(screen.getByRole('button', { name: /descargar/i }));
    expect(await screen.findByRole('alert')).toHaveTextContent(message);
  });

  it('nunca muestra el texto del backend: un error desconocido usa el mensaje genérico', async () => {
    const user = userEvent.setup();
    const raw = Object.assign(new Error('Traceback: sqlalchemy.exc.OperationalError'), { kind: 'otro' });
    renderControl({ download: vi.fn().mockRejectedValue(raw) });
    await user.click(screen.getByRole('button', { name: /descargar/i }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('No se pudo generar el archivo.');
    expect(alert).not.toHaveTextContent(/Traceback|sqlalchemy/);
  });

  it('el mensaje de un intento anterior desaparece al cambiar los filtros', async () => {
    const user = userEvent.setup();
    const download = vi.fn().mockRejectedValue(new CatalogExportError('failed', 500));
    const { rerender } = renderControl({ download });
    await user.click(screen.getByRole('button', { name: /descargar/i }));
    expect(await screen.findByRole('alert')).toBeInTheDocument();
    rerender(<CatalogDownload filters={{ ...FILTERS, type: 'proyecto' }} download={download} />);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });
});
