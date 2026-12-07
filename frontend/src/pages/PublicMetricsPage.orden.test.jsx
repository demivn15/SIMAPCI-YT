/**
 * Orden del Inicio (ajuste de interfaz): título, los indicadores principales justo debajo,
 * después los filtros y los gráficos, y la nota de fuente y fecha de corte al final. Sin el
 * texto de presentación que había bajo el título.
 */
import { screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../services/api';
import PublicMetricsPage from './PublicMetricsPage';
import { metricsApi, renderRoute } from '../testing/analysisFixtures';

vi.mock('../services/api', () => ({ api: { get: vi.fn() } }));

const antes = (a, b) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);

describe('Orden del Inicio', () => {
  beforeEach(() => {
    api.get.mockReset();
    api.get.mockImplementation(metricsApi);
  });

  it('título, indicadores, filtros, gráficos y al final la fuente', async () => {
    renderRoute('/inicio', '/inicio', <PublicMetricsPage />);
    const indicador = await screen.findByText('Índice h de la Escuela');
    const titulo = screen.getByRole('heading', { level: 1, name: 'La Escuela en cifras' });
    const filtros = screen.getByRole('combobox', { name: 'Cuartil SJR' });
    const grafico = screen.getByRole('heading', { name: 'Tipo de contribución' });
    const fuente = screen.getByText(/ORCID, OpenAlex, Crossref y\s+SCImago/);

    expect(antes(titulo, indicador)).toBe(true);
    expect(antes(indicador, filtros)).toBe(true);
    expect(antes(filtros, grafico)).toBe(true);
    expect(antes(grafico, fuente)).toBe(true);
    expect(fuente.closest('footer')).not.toBeNull();
  });

  it('ya no muestra el texto de presentación bajo el título', async () => {
    renderRoute('/inicio', '/inicio', <PublicMetricsPage />);
    await screen.findByText('Índice h de la Escuela');

    expect(screen.queryByText(/Lo que publican los profesores de la Escuela/)).not.toBeInTheDocument();
  });
});
