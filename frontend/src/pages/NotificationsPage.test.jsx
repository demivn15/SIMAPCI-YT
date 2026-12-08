/**
 * Pantalla de notificaciones (HU08): lista con el contador de no leídas, filtro «solo sin leer»,
 * marcar como leída (el contador baja), estado vacío, error con reintento y paginación.
 */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../services/api';
import NotificationsPage from './NotificationsPage';

vi.mock('../services/api', () => ({ api: { get: vi.fn(), patch: vi.fn() } }));

const NOTIF_A = {
  id: 'n1',
  title: 'Publicación verificada',
  message: 'El consejo verificó «Optimización estocástica».',
  is_read: false,
  product_id: 'p1',
  created_at: '2026-11-20T10:00:00',
};
const NOTIF_B = {
  id: 'n2',
  title: 'Producto cargado',
  message: 'Registraste «Métodos numéricos».',
  is_read: true,
  product_id: 'p2',
  created_at: '2026-11-18T09:00:00',
};

/** Mock con estado: api.get calcula desde `store`; api.patch marca como leída. */
function wireApi(initial = [NOTIF_A, NOTIF_B]) {
  const store = initial.map((n) => ({ ...n }));
  api.get.mockImplementation((url, config) => {
    const onlyUnread = config?.params?.only_unread ?? false;
    const visible = onlyUnread ? store.filter((n) => !n.is_read) : store;
    const unread = store.filter((n) => !n.is_read).length;
    const limit = config?.params?.limit ?? 10;
    const offset = config?.params?.offset ?? 0;
    return Promise.resolve({
      data: { unread, total: visible.length, items: visible.slice(offset, offset + limit) },
    });
  });
  api.patch.mockImplementation((url) => {
    const id = decodeURIComponent(url.split('/')[2]);
    const found = store.find((n) => n.id === id);
    if (found) found.is_read = true;
    return Promise.resolve({ data: { ...found } });
  });
  return store;
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <NotificationsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

describe('NotificationsPage', () => {
  beforeEach(() => {
    api.get.mockReset();
    api.patch.mockReset();
  });

  it('muestra el contador de no leídas y la lista de notificaciones', async () => {
    wireApi();
    renderPage();

    expect(await screen.findByText('Tienes 1 notificación sin leer.')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Publicación verificada' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Producto cargado' })).toBeInTheDocument();
    // Solo la no leída ofrece «Marcar como leída».
    expect(screen.getAllByRole('button', { name: /Marcar como leída/ })).toHaveLength(1);
  });

  it('al marcar como leída baja el contador y desaparece el botón', async () => {
    wireApi();
    const user = renderPage();

    await screen.findByText('Tienes 1 notificación sin leer.');
    await user.click(screen.getByRole('button', { name: /Marcar como leída/ }));

    expect(await screen.findByText('Estás al día: no tienes notificaciones sin leer.')).toBeInTheDocument();
    expect(api.patch).toHaveBeenCalledWith('/notifications/n1/read');
    expect(screen.queryByRole('button', { name: /Marcar como leída/ })).not.toBeInTheDocument();
  });

  it('el filtro «Solo sin leer» pide al backend only_unread=true', async () => {
    wireApi();
    const user = renderPage();

    await screen.findByText('Tienes 1 notificación sin leer.');
    await user.click(screen.getByRole('button', { name: 'Solo sin leer' }));

    expect(await screen.findByRole('heading', { name: 'Publicación verificada' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Producto cargado' })).not.toBeInTheDocument();
    expect(api.get).toHaveBeenLastCalledWith(
      '/notifications',
      expect.objectContaining({ params: expect.objectContaining({ only_unread: true }) }),
    );
  });

  it('sin notificaciones muestra el estado vacío', async () => {
    wireApi([]);
    renderPage();

    expect(
      await screen.findByText(/Todavía no tienes notificaciones/),
    ).toBeInTheDocument();
    expect(screen.getByText('Estás al día: no tienes notificaciones sin leer.')).toBeInTheDocument();
  });

  it('ante un error ofrece reintentar', async () => {
    api.get.mockRejectedValue(new Error('boom'));
    const user = renderPage();

    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudieron cargar tus notificaciones.');
    // Al reintentar con el servicio ya restablecido, carga la lista.
    wireApi();
    await user.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByRole('heading', { name: 'Publicación verificada' })).toBeInTheDocument();
  });

  it('pagina cuando hay más de una página', async () => {
    api.get.mockResolvedValue({
      data: {
        unread: 0,
        total: 25,
        items: Array.from({ length: 10 }, (_, i) => ({
          id: `x${i}`,
          title: `Aviso ${i}`,
          message: 'mensaje',
          is_read: true,
          product_id: null,
          created_at: '2026-11-20T10:00:00',
        })),
      },
    });
    const user = renderPage();

    const pager = await screen.findByRole('navigation', { name: 'Paginación de notificaciones' });
    expect(within(pager).getByText('Página 1 de 3')).toBeInTheDocument();
    expect(within(pager).getByRole('button', { name: 'Anteriores' })).toBeDisabled();

    await user.click(within(pager).getByRole('button', { name: 'Siguientes' }));
    expect(api.get).toHaveBeenLastCalledWith(
      '/notifications',
      expect.objectContaining({ params: expect.objectContaining({ offset: 10 }) }),
    );
  });
});
