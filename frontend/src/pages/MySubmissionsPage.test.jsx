/**
 * Mis envíos (HU12 y CA23): el profesor ve sus obras con su estado, el motivo de un rechazo y el
 * enlace al catálogo de las verificadas, y puede filtrar por estado.
 */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../services/api';
import MySubmissionsPage from './MySubmissionsPage';

vi.mock('../services/api', () => ({ api: { get: vi.fn() } }));

const OBRAS = [
  { id: 'p1', type: 'publicacion', title: 'Pendiente de revisar', year: 2026, status: 'cargado', source: 'manual',
    created_at: '2026-12-03T10:00:00' },
  { id: 'p2', type: 'publicacion', title: 'Rechazada por el consejo', year: 2025, status: 'rechazado', source: 'manual',
    review_reason: 'Falta el DOI de la versión publicada.', created_at: '2026-12-02T10:00:00' },
  { id: 'p3', type: 'publicacion', title: 'Importada y verificada', year: 2024, status: 'verificado', source: 'orcid',
    created_at: '2026-12-01T10:00:00' },
];

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <MySubmissionsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

describe('MySubmissionsPage', () => {
  beforeEach(() => api.get.mockReset());

  it('CP-01: muestra cada obra con su estado, el motivo del rechazo y el enlace de la verificada', async () => {
    api.get.mockResolvedValue({ data: OBRAS });
    renderPage();
    expect(await screen.findByText('1 pendientes de revisión · 1 verificadas · 1 rechazadas')).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith('/products/mine');
    expect(screen.getByText('Pendiente de revisión')).toBeInTheDocument();
    expect(screen.getByText('Falta el DOI de la versión publicada.')).toBeInTheDocument();
    expect(screen.getByText(/Importada de ORCID/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Ver en el catálogo público' })).toHaveAttribute('href', '/produccion/p3');
  });

  it('CP-02: filtra por estado', async () => {
    api.get.mockResolvedValue({ data: OBRAS });
    const user = renderPage();
    await screen.findByText('Pendiente de revisar');
    await user.click(screen.getByRole('button', { name: 'Rechazadas' }));
    expect(screen.getByText('Rechazada por el consejo')).toBeInTheDocument();
    expect(screen.queryByText('Pendiente de revisar')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Rechazadas' })).toHaveAttribute('aria-pressed', 'true');
  });

  it('CP-03: sin obras invita a registrar o importar', async () => {
    api.get.mockResolvedValue({ data: [] });
    renderPage();
    expect(await screen.findByText(/Todavía no tienes obras registradas/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Importar desde ORCID/ })).toHaveAttribute('href', '/importar-orcid');
  });
});
