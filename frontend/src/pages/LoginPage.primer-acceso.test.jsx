/**
 * D-21 · T-HU01-06 (PGPCECMC-23), CA01: el aviso de cuenta creada se ve después del inicio de
 * sesión completo, con la aplicación entera (AuthProvider, rutas protegidas y panel).
 * Responsable: Camilo Vásquez (tester).
 *
 * LoginPage.test.jsx simula useAuth sin sesión, así que no veía que, al refrescar el perfil,
 * LoginPage redirige al panel sin el estado que activa el aviso. Aquí /auth/me responde 401
 * hasta que el inicio de sesión se completa, como en el navegador.
 */
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ACCOUNT_CREATED_MESSAGE } from '../utils/loginMessages';

vi.mock('../services/api', () => ({ api: { get: vi.fn(), post: vi.fn() } }));

const sinSesion = Object.assign(new Error('HTTP 401'), { response: { status: 401 } });
const MARIA = { username: 'mgarcia', name: 'María García', email: 'mgarcia@yachaytech.edu.ec', role: 'professor' };

// App crea su QueryClient al importarse: cada caso importa una aplicación nueva para que el
// perfil guardado por el caso anterior no cuente como sesión abierta.
let App;
let api;

beforeEach(async () => {
  vi.resetModules();
  ({ api } = await import('../services/api'));
  ({ default: App } = await import('../App'));
});

function simularBackend(accountCreated) {
  let conSesion = false;
  vi.mocked(api.get).mockImplementation(async (url) => {
    if (url === '/auth/me' && conSesion) return { data: MARIA };
    throw sinSesion;
  });
  vi.mocked(api.post).mockImplementation(async (url) => {
    if (url !== '/auth/login') throw sinSesion;
    conSesion = true;
    return { data: { message: 'Login successful', username: 'mgarcia', account_created: accountCreated } };
  });
}

async function iniciarSesion() {
  const usuario = userEvent.setup();
  window.history.pushState({}, '', '/login');
  render(<App />);
  await usuario.type(await screen.findByPlaceholderText('p. ej., jperez'), 'mgarcia');
  await usuario.type(screen.getByPlaceholderText('••••••••'), 'Clave-Prof-2026!');
  await usuario.click(screen.getByRole('button', { name: 'Iniciar sesión' }));
}

describe('D-21 · aviso de cuenta creada con el inicio de sesión completo (CA01)', () => {
  it('CP-05: en el primer acceso el panel muestra el aviso de cuenta creada', async () => {
    simularBackend(true);
    await iniciarSesion();

    expect(await screen.findByText(ACCOUNT_CREATED_MESSAGE)).toBeInTheDocument();
    expect(screen.getByText(/Hola, María García/)).toBeInTheDocument();
    expect(window.location.pathname).toBe('/dashboard');
  });

  it('CP-06: en los accesos siguientes el panel no repite el aviso', async () => {
    simularBackend(false);
    await iniciarSesion();

    expect(await screen.findByText(/Hola, María García/)).toBeInTheDocument();
    expect(screen.queryByText(ACCOUNT_CREATED_MESSAGE)).not.toBeInTheDocument();
    expect(window.location.pathname).toBe('/dashboard');
  });
});
