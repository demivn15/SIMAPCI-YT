/**
 * CA27 en Comparar docentes: la lista de profesores trae también a los que no tienen obras (en
 * cero), pero no se pueden comparar porque no tienen ficha.
 */
import { screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../services/api';
import ComparePage from './ComparePage';
import { PROFESSORS, metricsApi, renderRoute } from '../testing/analysisFixtures';

vi.mock('../services/api', () => ({ api: { get: vi.fn() } }));

const EVA = {
  id: 'e', full_name: 'Eva Ruiz', department: 'Matemáticas', products: 0, citations: 0,
  products_with_citations: 0, h_index: 0, Q1: 0, Q2: 0, Q3: 0, Q4: 0, sin_cuartil: 0,
  first_year: null, last_year: null, main_research_line: null, coauthored_in_school: 0,
  betweenness: null, community: null,
};

describe('Comparar docentes con profesores sin obras (CA27)', () => {
  beforeEach(() => {
    api.get.mockReset();
    api.get.mockImplementation((url, config) =>
      url === '/metrics/professors'
        ? Promise.resolve({ data: { items: [...PROFESSORS.items, EVA] } })
        : metricsApi(url, config),
    );
  });

  it('CP-01: el buscador no ofrece a un profesor sin obras', async () => {
    const user = renderRoute('/comparar?ids=a', '/comparar', <ComparePage />);
    await screen.findByText('Agregue al menos dos profesores para comparar.');
    await user.type(screen.getByRole('searchbox', { name: 'Buscar profesor para agregar' }), 'eva');
    expect(screen.queryByRole('button', { name: /Eva Ruiz/ })).not.toBeInTheDocument();
  });

  it('CP-02: si llega en la URL, se trata como un profesor sin obras con estos filtros', async () => {
    renderRoute('/comparar?ids=a,e', '/comparar', <ComparePage />);
    expect(await screen.findByText('Profesor sin obras con estos filtros')).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
  });
});
