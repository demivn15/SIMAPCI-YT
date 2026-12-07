/**
 * Métricas por profesor en el inicio - HU09 (CA25 y CA27), lado de la pantalla.
 * Parte de T-HU09-06: publicaciones, citas e índice h por profesor; los que no tienen obras, en cero.
 */
import { render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import ProfessorsSummary from './ProfessorsSummary';
import ProfessorsTable from './ProfessorsTable';

const FILAS = [
  { id: 'a', full_name: 'Ana Morales', products: 5, citations: 30, h_index: 4, Q1: 1, Q2: 0, Q3: 0, Q4: 0,
    first_year: 2019, last_year: 2024, main_research_line: 'Ciencia de datos', department: 'Matemáticas', betweenness: 0.1 },
  { id: 'e', full_name: 'Eva Ruiz', products: 0, citations: 0, h_index: 0, Q1: 0, Q2: 0, Q3: 0, Q4: 0,
    first_year: null, last_year: null, main_research_line: null, department: 'Matemáticas', betweenness: null },
];

const renderizar = (ui) => render(<MemoryRouter>{ui}</MemoryRouter>);

describe('ProfessorsSummary (inicio)', () => {
  it('muestra publicaciones, citas e índice h de cada profesor', () => {
    renderizar(<ProfessorsSummary professors={FILAS} />);
    const ana = screen.getByRole('row', { name: /Ana Morales/ });
    expect(within(ana).getAllByRole('cell').map((cell) => cell.textContent)).toEqual(['5', '30', '4']);
    expect(within(ana).getByRole('link', { name: 'Ana Morales' })).toHaveAttribute('href', '/docentes/a');
  });

  it('el profesor sin obras aparece en cero, sin enlace a una ficha vacía (CA27)', () => {
    renderizar(<ProfessorsSummary professors={FILAS} />);
    const eva = screen.getByRole('row', { name: /Eva Ruiz/ });
    expect(within(eva).getAllByRole('cell').map((cell) => cell.textContent)).toEqual(['0', '0', '0']);
    expect(within(eva).queryByRole('link')).not.toBeInTheDocument();
    expect(screen.getByText(/1 sin obras registradas aparecen en cero/)).toBeInTheDocument();
  });
});

describe('ProfessorsTable (Docentes) con profesores sin obras', () => {
  it('muestra «Sin obras registradas» y el periodo vacío sin romperse', () => {
    renderizar(<ProfessorsTable professors={FILAS} />);
    const eva = screen.getByRole('row', { name: /Eva Ruiz/ });
    expect(within(eva).getByText('Sin obras registradas')).toBeInTheDocument();
    expect(within(eva).getAllByText('—').length).toBeGreaterThanOrEqual(2);
  });
});
