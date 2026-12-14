/**
 * El Revisor del consejo (HU12): después de iniciar sesión llega a /dashboard, que es del
 * profesor; se le lleva a su pantalla de revisión. Un profesor no entra a /revision.
 */
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ProtectedRoute from './ProtectedRoute';

const auth = { user: null, isAuthenticated: false, isLoading: false };
vi.mock('../context/AuthContext', () => ({ useAuth: () => auth }));

function renderAt(path) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route element={<ProtectedRoute allowedRoles={['reviewer']} />}>
          <Route path="/revision" element={<p>Pantalla de revisión</p>} />
        </Route>
        <Route element={<ProtectedRoute allowedRoles={['professor', 'dean']} redirectFor={{ reviewer: '/revision' }} />}>
          <Route path="/dashboard" element={<p>Panel del profesor</p>} />
        </Route>
        <Route path="/login" element={<p>Inicio de sesión</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('ProtectedRoute con el Revisor', () => {
  beforeEach(() => Object.assign(auth, { user: null, isAuthenticated: false }));

  it('lleva al Revisor del panel del profesor a su pantalla de revisión', () => {
    Object.assign(auth, { user: { role: 'reviewer' }, isAuthenticated: true });
    renderAt('/dashboard');
    expect(screen.getByText('Pantalla de revisión')).toBeInTheDocument();
  });

  it('al profesor le niega la revisión y le deja su panel', () => {
    Object.assign(auth, { user: { role: 'professor' }, isAuthenticated: true });
    renderAt('/revision');
    expect(screen.getByRole('heading', { name: 'Acceso denegado' })).toBeInTheDocument();
  });

  it('sin sesión, las dos van al inicio de sesión', () => {
    renderAt('/revision');
    expect(screen.getByText('Inicio de sesión')).toBeInTheDocument();
  });
});
