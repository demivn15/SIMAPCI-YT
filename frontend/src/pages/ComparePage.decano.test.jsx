/**
 * «Comparar docentes» es solo del decano (pedido del cliente). Se monta la aplicación completa
 * (rutas, AuthProvider y ProtectedRoute reales) con el backend simulado: /auth/me responde el rol.
 */
import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../services/api';

vi.mock('../services/api', () => ({ api: { get: vi.fn(), post: vi.fn() } }));

// Se monta App completa (con módulos recargados): en equipos lentos tarda más de 1 s.
const ESPERA = { timeout: 10000 };

const noAutorizado = () => Object.assign(new Error('HTTP 401'), { response: { status: 401 } });

function backend(role) {
  vi.mocked(api.get).mockImplementation(async (ruta) => {
    if (ruta === '/auth/me') {
      if (!role) throw noAutorizado();
      return { data: { username: 'u', name: 'Usuario', email: 'u@yachaytech.edu.ec', role } };
    }
    if (ruta === '/metrics/filters') {
      return { data: { departments: [], year_min: 2020, year_max: 2026, affiliations: ['all', 'yachay'], contribution_types: [], quartiles: [] } };
    }
    if (ruta === '/metrics/professors') return { data: { items: [] } };
    return { data: { items: [], nodes: [], edges: [], communities: [] } };
  });
}

// La aplicación guarda la sesión en un QueryClient de módulo: se importa de nuevo en cada prueba.
async function abrir(ruta) {
  vi.resetModules();
  const { default: App } = await import('../App');
  window.history.pushState({}, '', ruta);
  render(<App />);
}

beforeEach(() => {
  vi.mocked(api.get).mockReset();
});

describe('Comparar docentes solo para el decano', () => {
  it('el decano abre la página', async () => {
    backend('dean');
    await abrir('/comparar');
    expect(await screen.findByRole('heading', { level: 1, name: 'Comparar docentes' }, ESPERA)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Comparar docentes/ })).toBeInTheDocument();
  });

  it('un profesor ve «Acceso denegado» y no tiene la pestaña', async () => {
    backend('professor');
    await abrir('/comparar');
    expect(await screen.findByRole('heading', { name: 'Acceso denegado' }, ESPERA)).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /Comparar docentes/ })).not.toBeInTheDocument();
  });

  it('un visitante sin sesión va al inicio de sesión', async () => {
    backend(null);
    await abrir('/comparar');
    await vi.waitFor(() => expect(window.location.pathname).toBe('/login'), ESPERA);
  });
});
