/**
 * Revisión del consejo (HU12, CA35, CA36, CA38): lista de pendientes, aprobar y rechazar con
 * motivo obligatorio, ambas con confirmación, y los mensajes de resultado y de error.
 */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../services/api';
import ReviewQueuePage from './ReviewQueuePage';

vi.mock('../services/api', () => ({ api: { get: vi.fn(), patch: vi.fn() } }));

const OBRA_A = {
  id: 'p1', type: 'publicacion', title: 'Redes neuronales para series de tiempo', authors: ['Ana Morales', 'Luis Paredes'],
  year: 2025, research_line: 'Inteligencia artificial', doi: '10.1000/xyz', venue: 'Revista de Computación',
  abstract: 'Un resumen.', created_at: '2026-12-01T10:00:00',
};
const OBRA_B = {
  id: 'p2', type: 'proyecto', title: 'Modelos de difusión', authors: ['Pía Torres'], year: 2026,
  research_line: 'Computación científica', project_code: 'ECMC-2026-01', created_at: '2026-12-02T10:00:00',
};

function wire(store = [OBRA_A, OBRA_B]) {
  const pendientes = [...store];
  api.get.mockImplementation(() => Promise.resolve({ data: [...pendientes] }));
  api.patch.mockImplementation((url, body) => {
    const id = decodeURIComponent(url.split('/')[2]);
    pendientes.splice(pendientes.findIndex((p) => p.id === id), 1);
    return Promise.resolve({ data: { id, status: body.decision } });
  });
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <ReviewQueuePage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

const item = (title) => screen.getByRole('heading', { name: title }).closest('li');

describe('ReviewQueuePage', () => {
  beforeEach(() => {
    api.get.mockReset();
    api.patch.mockReset();
  });

  it('CP-01: lista las obras pendientes con sus datos', async () => {
    wire();
    renderPage();
    expect(await screen.findByText('2 obras pendientes.')).toBeInTheDocument();
    const a = item(OBRA_A.title);
    expect(within(a).getByText('Ana Morales; Luis Paredes')).toBeInTheDocument();
    expect(within(a).getByRole('link', { name: /10.1000\/xyz/ })).toHaveAttribute('href', 'https://doi.org/10.1000/xyz');
    expect(within(item(OBRA_B.title)).getByText('ECMC-2026-01')).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith('/products/review-queue');
  });

  it('CP-02: aprobar pide confirmación y envía «verificado» sin motivo', async () => {
    wire();
    const user = renderPage();
    await screen.findByText('2 obras pendientes.');
    await user.click(within(item(OBRA_A.title)).getByRole('button', { name: 'Aprobar' }));
    expect(api.patch).not.toHaveBeenCalled();
    await user.click(screen.getByRole('button', { name: 'Confirmar aprobación' }));

    expect(api.patch).toHaveBeenCalledWith('/products/p1/review', { decision: 'verificado' });
    expect(await screen.findByText(/Se aprobó «Redes neuronales para series de tiempo»/)).toBeInTheDocument();
    expect(await screen.findByText('1 obra pendiente.')).toBeInTheDocument();
  });

  it('CP-03: rechazar exige el motivo y lo envía', async () => {
    wire();
    const user = renderPage();
    await screen.findByText('2 obras pendientes.');
    await user.click(within(item(OBRA_B.title)).getByRole('button', { name: 'Rechazar' }));
    const confirmar = screen.getByRole('button', { name: 'Confirmar rechazo' });
    expect(confirmar).toBeDisabled();

    await user.type(screen.getByLabelText(/Motivo del rechazo/), '  Falta el código aprobado por el consejo.  ');
    await user.click(confirmar);
    expect(api.patch).toHaveBeenCalledWith('/products/p2/review', {
      decision: 'rechazado',
      reason: 'Falta el código aprobado por el consejo.',
    });
    expect(await screen.findByText(/Se rechazó «Modelos de difusión»/)).toBeInTheDocument();
  });

  it('CP-04: cancelar no envía nada', async () => {
    wire();
    const user = renderPage();
    await screen.findByText('2 obras pendientes.');
    await user.click(within(item(OBRA_A.title)).getByRole('button', { name: 'Rechazar' }));
    await user.click(screen.getByRole('button', { name: 'Cancelar' }));
    expect(within(item(OBRA_A.title)).getByRole('button', { name: 'Aprobar' })).toBeInTheDocument();
    expect(api.patch).not.toHaveBeenCalled();
  });

  it('CP-05: si otra persona ya la revisó, lo dice y actualiza la lista', async () => {
    wire([OBRA_A]);
    api.patch.mockRejectedValueOnce(Object.assign(new Error('400'), { response: { status: 400 } }));
    const user = renderPage();
    await screen.findByText('1 obra pendiente.');
    await user.click(screen.getByRole('button', { name: 'Aprobar' }));
    await user.click(screen.getByRole('button', { name: 'Confirmar aprobación' }));
    expect(await screen.findByText(/ya fue revisada por otra persona del consejo/)).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledTimes(2);
  });

  it('CP-06: sin pendientes muestra el estado vacío', async () => {
    wire([]);
    renderPage();
    expect(await screen.findByText('No hay obras pendientes de revisión.')).toBeInTheDocument();
  });
});
