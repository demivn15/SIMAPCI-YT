/**
 * Inicio del profesor: «Accesos rápidos», como en el prototipo. Solo aparecen las acciones
 * que ya funcionan (registrar publicación y proyecto, importar desde ORCID y ver sus envíos).
 */
import { Link, useLocation } from 'react-router-dom';
import { BookOpen, DownloadCloud, FileStack, FolderPlus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { ACCOUNT_CREATED_MESSAGE } from '../utils/loginMessages';

export default function DashboardPage() {
  const { user } = useAuth();
  // T-HU01-06 (PGPCECMC-23), CA01: confirmación del registro en el primer acceso
  const accountCreated = useLocation().state?.accountCreated === true;

  return (
    <>
      {accountCreated && (
        <div className="notice-success" role="status">
          {ACCOUNT_CREATED_MESSAGE}
        </div>
      )}
      <section aria-labelledby="quick-actions-title">
        <p className="greeting">Hola, {user?.name}</p>
        <h1 id="quick-actions-title" className="display page-title">
          Accesos rápidos
        </h1>
        <div className="quick-actions">
          <Link to="/products/new?tipo=publicacion">
            <BookOpen aria-hidden="true" />
            <strong>Registrar obra de relevancia</strong>
            <span>Artículos, capítulos de libro, proceedings y libros</span>
          </Link>
          <Link to="/products/new?tipo=proyecto">
            <FolderPlus aria-hidden="true" />
            <strong>Registrar proyecto</strong>
            <span>Agregue su proyecto de investigación</span>
          </Link>
          <Link to="/importar-orcid">
            <DownloadCloud aria-hidden="true" />
            <strong>Importar desde ORCID</strong>
            <span>Traiga las obras públicas de su perfil ORCID</span>
          </Link>
          <Link to="/mis-envios">
            <FileStack aria-hidden="true" />
            <strong>Mis envíos</strong>
            <span>Vea qué está pendiente, verificado o rechazado y por qué</span>
          </Link>
        </div>
      </section>
    </>
  );
}
