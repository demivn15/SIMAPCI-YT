/**
 * Mis envíos - HU12 y HU08 (CA23).
 *
 * El profesor ve todas sus obras con su estado: pendiente de revisión del consejo, verificada o
 * rechazada con el motivo. Antes solo se enteraba por las notificaciones. Desde aquí también
 * llega a la importación desde ORCID.
 */
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { AlertCircle, DownloadCloud, FilePlus, Inbox } from 'lucide-react';
import { getMyProducts } from '../services/submissionService';
import { PRODUCT_TYPES } from '../constants/products';
import { SOURCE_LABELS, STATUS_LABELS } from '../constants/submissions';

const TYPE_LABELS = Object.fromEntries(PRODUCT_TYPES.map((t) => [t.value, t.label]));

const FILTERS = [
  { value: 'todas', label: 'Todas' },
  { value: 'cargado', label: 'Pendientes' },
  { value: 'verificado', label: 'Verificadas' },
  { value: 'rechazado', label: 'Rechazadas' },
];

const dateFormatter = new Intl.DateTimeFormat('es-EC', { day: 'numeric', month: 'long', year: 'numeric' });

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '' : dateFormatter.format(date);
}

export default function MySubmissionsPage() {
  const [filter, setFilter] = useState('todas');
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ['my-products'], queryFn: getMyProducts });

  const all = data ?? [];
  const items = filter === 'todas' ? all : all.filter((p) => p.status === filter);
  const count = (status) => all.filter((p) => p.status === status).length;

  return (
    <section aria-labelledby="submissions-title">
      <p className="greeting">Mi panel</p>
      <h1 id="submissions-title" className="display page-title">
        Mis envíos
      </h1>

      <div className="submissions-actions">
        <Link to="/products/new?tipo=publicacion" className="btn btn-outline">
          <FilePlus size={16} aria-hidden="true" />
          Registrar una obra
        </Link>
        <Link to="/importar-orcid" className="btn btn-outline">
          <DownloadCloud size={16} aria-hidden="true" />
          Importar desde ORCID
        </Link>
      </div>

      {isPending ? (
        <div className="notif-state" role="status">
          <div className="spinner" aria-hidden="true" />
          <p>Cargando tus obras…</p>
        </div>
      ) : isError ? (
        <div className="notice notice-error" role="alert">
          <AlertCircle size={18} aria-hidden="true" />
          <span>
            No se pudieron cargar tus obras.{' '}
            <button type="button" className="link-button" onClick={() => refetch()}>
              Reintentar
            </button>
          </span>
        </div>
      ) : all.length === 0 ? (
        <div className="notif-state" role="status">
          <Inbox size={40} aria-hidden="true" className="notif-empty-icon" />
          <p>Todavía no tienes obras registradas. Regístralas a mano o impórtalas desde ORCID.</p>
        </div>
      ) : (
        <>
          <p className="notif-counter">
            {count('cargado')} pendientes de revisión · {count('verificado')} verificadas · {count('rechazado')}{' '}
            rechazadas
          </p>
          <div className="notif-filters submission-filters" role="group" aria-label="Filtrar por estado">
            {FILTERS.map((option) => (
              <button
                key={option.value}
                type="button"
                className={`notif-chip${filter === option.value ? ' is-active' : ''}`}
                aria-pressed={filter === option.value}
                onClick={() => setFilter(option.value)}
              >
                {option.label}
              </button>
            ))}
          </div>

          {items.length === 0 ? (
            <p className="notif-state">No hay obras con este estado.</p>
          ) : (
            <ul className="submission-list">
              {items.map((product) => (
                <li key={product.id} className="submission-item">
                  <div className="submission-head">
                    <h2 className="submission-title">{product.title}</h2>
                    <span className={`status-badge is-${product.status}`}>
                      {STATUS_LABELS[product.status] ?? product.status}
                    </span>
                  </div>
                  <p className="submission-meta">
                    {TYPE_LABELS[product.type] ?? product.type} · {product.year} ·{' '}
                    {SOURCE_LABELS[product.source] ?? product.source} · Registrada el {formatDate(product.created_at)}
                  </p>
                  {product.status === 'rechazado' && product.review_reason && (
                    <p className="submission-reason">
                      <strong>Motivo del rechazo:</strong> {product.review_reason}
                    </p>
                  )}
                  {product.status === 'verificado' && (
                    <Link to={`/produccion/${product.id}`} className="submission-link">
                      Ver en el catálogo público
                    </Link>
                  )}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
}
