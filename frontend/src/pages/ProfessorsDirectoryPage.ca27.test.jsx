/**
 * CA27 (PR-HU09-02, PGPCECMC-116): un profesor sin obras aparece en Docentes con todo en cero,
 * sin enlace a una ficha que no existe y sin datos inventados.
 */
import { screen, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../services/api';
import ProfessorsDirectoryPage from './ProfessorsDirectoryPage';
import { PROFESSORS, metricsApi, renderRoute } from '../testing/analysisFixtures';

vi.mock('../services/api', () => ({ api: { get: vi.fn() } }));

const EVA = {
  id: 'e', full_name: 'Eva Ruiz', department: 'Matemáticas', products: 0, citations: 0,
  products_with_citations: 0, h_index: 0, Q1: 0, Q2: 0, Q3: 0, Q4: 0, sin_cuartil: 0,
  first_year: null, last_year: null, main_research_line: null, coauthored_in_school: 0,
  betweenness: null, community: null,
};

describe('Docentes con profesores sin obras (CA27)', () => {
  beforeEach(() => {
    api.get.mockReset();
    api.get.mockImplementation((url, config) =>
      url === '/metrics/professors'
        ? Promise.resolve({ data: { items: [...PROFESSORS.items, EVA] } })
        : metricsApi(url, config),
    );
  });

  it('CP-01: aparece con todo en cero, sin enlace y sin periodo ni línea inventados', async () => {
    renderRoute('/docentes', '/docentes', <ProfessorsDirectoryPage />);
    const table = await screen.findByRole('table');
    const row = within(table).getByRole('rowheader', { name: /Eva Ruiz/ }).closest('tr');

    expect(within(row).queryByRole('link')).not.toBeInTheDocument();
    expect(within(row).getByText('Sin obras registradas')).toBeInTheDocument();
    const cells = within(row).getAllByRole('cell').map((cell) => cell.textContent);
    expect(cells.at(-1)).toBe('—');
    expect(row.textContent).not.toMatch(/null|undefined|NaN/);
    expect(screen.getByText('4 de 4 profesores')).toBeInTheDocument();
  });

  it('CP-02: queda al final al ordenar por obras', async () => {
    renderRoute('/docentes', '/docentes', <ProfessorsDirectoryPage />);
    const table = await screen.findByRole('table');
    const names = within(table).getAllByRole('rowheader').map((cell) => cell.textContent);
    expect(names.at(-1)).toMatch(/^Eva Ruiz/);
  });
});
