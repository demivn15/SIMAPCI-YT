/**
 * T-HU10-02 (PGPCECMC-78) - El gráfico de evolución se adapta a móvil y escritorio.
 *
 * El diseño fino (alto, apilado de la cabecera) lo hace el CSS por media queries y no se puede
 * medir en happy-dom; aquí se comprueba lo que sí es lógica del componente: que detecta el ancho
 * con `matchMedia`, marca la variante del gráfico, reacciona cuando la pantalla cambia de tamaño y
 * mantiene el control de periodo y los títulos en ambos tamaños.
 */
import { act, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import TimelineChart from './TimelineChart';

const TIMELINE = [
  { year: 2008, Q1: 1, Q2: 0, Q3: 0, Q4: 0, sin_cuartil: 0 }, // anterior a 2010: habilita el toggle
  { year: 2015, Q1: 2, Q2: 1, Q3: 0, Q4: 0, sin_cuartil: 1 },
  { year: 2024, Q1: 3, Q2: 2, Q3: 1, Q4: 0, sin_cuartil: 0 },
];

const originalMatchMedia = window.matchMedia;

/** matchMedia controlable: fija si la query se cumple y permite emitir un cambio de tamaño. */
function mockMatchMedia(initialMatches) {
  const listeners = new Set();
  let matches = initialMatches;
  window.matchMedia = vi.fn().mockImplementation((query) => ({
    get matches() {
      return matches;
    },
    media: query,
    addEventListener: (_event, cb) => listeners.add(cb),
    removeEventListener: (_event, cb) => listeners.delete(cb),
    addListener: (cb) => listeners.add(cb),
    removeListener: (cb) => listeners.delete(cb),
    dispatchEvent: () => true,
  }));
  return {
    emit(next) {
      matches = next;
      act(() => listeners.forEach((cb) => cb({ matches: next })));
    },
  };
}

const chartOf = (container) => container.querySelector('.metrics-chart');

afterEach(() => {
  window.matchMedia = originalMatchMedia;
});

describe('TimelineChart (gráfico de evolución responsive)', () => {
  it('CP-01 · en escritorio marca la variante «desktop» y conserva título y control de periodo', () => {
    mockMatchMedia(false); // no es una pantalla estrecha
    const { container } = render(<TimelineChart timeline={TIMELINE} />);

    expect(screen.getByRole('heading', { name: 'Publicaciones por año' })).toBeInTheDocument();
    expect(chartOf(container)).toHaveAttribute('data-variant', 'desktop');
    const periodo = screen.getByRole('group', { name: 'Periodo del gráfico' });
    expect(within(periodo).getByRole('button', { name: /Desde 2010/ })).toBeInTheDocument();
    expect(within(periodo).getByRole('button', { name: /Toda la serie/ })).toBeInTheDocument();
  });

  it('CP-02 · en una pantalla estrecha marca la variante «mobile»', () => {
    mockMatchMedia(true); // (max-width: 640px) se cumple
    const { container } = render(<TimelineChart timeline={TIMELINE} />);

    expect(chartOf(container)).toHaveAttribute('data-variant', 'mobile');
  });

  it('CP-03 · cambia de variante cuando la pantalla pasa de escritorio a móvil', () => {
    const media = mockMatchMedia(false);
    const { container } = render(<TimelineChart timeline={TIMELINE} />);
    expect(chartOf(container)).toHaveAttribute('data-variant', 'desktop');

    media.emit(true); // el usuario gira el móvil o encoge la ventana
    expect(chartOf(container)).toHaveAttribute('data-variant', 'mobile');
  });
});
