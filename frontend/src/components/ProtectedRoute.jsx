import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

/**
 * `redirectFor` lleva a otra página a un rol que no está entre los permitidos, en lugar de
 * mostrarle «Acceso denegado». Así el Revisor, que tras iniciar sesión llega a /dashboard, va a
 * su pantalla de revisión (HU12).
 */
export default function ProtectedRoute({ allowedRoles, redirectFor }) {
  const { user, isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="portal-state" role="status">
        <div>
          <div className="spinner" aria-hidden="true"></div>
          <p>Verificando sesión...</p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  // Authenticated but without one of the required roles: show 403 instead of the private page.
  // This only improves the UX; the backend enforces the real authorization on every private endpoint.
  if (allowedRoles && !allowedRoles.includes(user?.role)) {
    if (redirectFor?.[user?.role]) return <Navigate to={redirectFor[user.role]} replace />;
    return (
      <div className="portal-state">
        <div role="alert">
          <h1 className="display">Acceso denegado</h1>
          <p>Su cuenta no tiene los permisos necesarios para ver esta página.</p>
        </div>
      </div>
    );
  }

  return <Outlet />;
}
