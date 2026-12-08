/**
 * Pantalla de notificaciones del profesor - HU08 («la pantalla que las muestra»).
 *
 * Lee las notificaciones propias con el contador de no leídas (CA24) y deja marcarlas como
 * leídas una por una, con lo que el contador baja. El backend ya aísla por propietario: solo
 * llegan las del profesor con sesión. La ruta está protegida (profesor y decano).
 *
 * Estados: cargando, error (con reintento), vacío (distinto si el filtro es «solo sin leer») y
 * la lista paginada de la más reciente a la más antigua.
 */
import { useState } from 'react';
import { useMutation, useQuery, useQueryClient, keepPreviousData } from '@tanstack/react-query';
import { AlertCircle, Bell, Check, Inbox } from 'lucide-react';
import {
  NOTIFICATIONS_PAGE_SIZE,
  listNotifications,
  markNotificationRead,
} from '../services/notificationService';

const dateFormatter = new Intl.DateTimeFormat('es-EC', {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
});

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '' : dateFormatter.format(date);
}

export default function NotificationsPage() {
  const queryClient = useQueryClient();
  const [onlyUnread, setOnlyUnread] = useState(false);
  const [page, setPage] = useState(1);

  const { data, isPending, isError, refetch, isFetching } = useQuery({
    queryKey: ['notifications', { onlyUnread, page }],
    queryFn: () => listNotifications({ onlyUnread, page }),
    placeholderData: keepPreviousData,
  });

  const markRead = useMutation({
    mutationFn: markNotificationRead,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
  });

  const changeFilter = (value) => {
    setOnlyUnread(value);
    setPage(1);
  };

  const unread = data?.unread ?? 0;
  const total = data?.total ?? 0;
  const items = data?.items ?? [];
  const totalPages = Math.max(1, Math.ceil(total / NOTIFICATIONS_PAGE_SIZE));

  return (
    <section aria-labelledby="notifications-title">
      <p className="greeting">Mi panel</p>
      <h1 id="notifications-title" className="display page-title">
        Notificaciones
      </h1>

      <p className="notif-counter" aria-live="polite">
        {unread > 0
          ? `Tienes ${unread} ${unread === 1 ? 'notificación sin leer' : 'notificaciones sin leer'}.`
          : 'Estás al día: no tienes notificaciones sin leer.'}
      </p>

      <div className="notif-filters" role="group" aria-label="Filtrar notificaciones">
        <button
          type="button"
          className={`notif-chip${!onlyUnread ? ' is-active' : ''}`}
          aria-pressed={!onlyUnread}
          onClick={() => changeFilter(false)}
        >
          Todas
        </button>
        <button
          type="button"
          className={`notif-chip${onlyUnread ? ' is-active' : ''}`}
          aria-pressed={onlyUnread}
          onClick={() => changeFilter(true)}
        >
          Solo sin leer
        </button>
      </div>

      {isPending ? (
        <div className="notif-state" role="status">
          <div className="spinner" aria-hidden="true" />
          <p>Cargando notificaciones…</p>
        </div>
      ) : isError ? (
        <div className="notice notice-error" role="alert">
          <AlertCircle size={18} aria-hidden="true" />
          <span>
            No se pudieron cargar tus notificaciones.{' '}
            <button type="button" className="link-button" onClick={() => refetch()}>
              Reintentar
            </button>
          </span>
        </div>
      ) : items.length === 0 ? (
        <div className="notif-state" role="status">
          <Inbox size={40} aria-hidden="true" className="notif-empty-icon" />
          <p>
            {onlyUnread
              ? 'No tienes notificaciones sin leer.'
              : 'Todavía no tienes notificaciones. Aquí verás los avisos cuando registres una obra o el consejo revise tus publicaciones.'}
          </p>
        </div>
      ) : (
        <>
          <ul className="notif-list" aria-busy={isFetching}>
            {items.map((item) => (
              <li
                key={item.id}
                className={`notif-item${item.is_read ? '' : ' is-unread'}`}
              >
                <span className="notif-icon" aria-hidden="true">
                  <Bell size={18} />
                </span>
                <div className="notif-body">
                  <div className="notif-head">
                    <h2 className="notif-title">{item.title}</h2>
                    {!item.is_read && <span className="notif-dot" aria-label="Sin leer" />}
                  </div>
                  <p className="notif-message">{item.message}</p>
                  <time className="notif-date" dateTime={item.created_at}>
                    {formatDate(item.created_at)}
                  </time>
                </div>
                {!item.is_read && (
                  <button
                    type="button"
                    className="btn btn-outline notif-mark"
                    onClick={() => markRead.mutate(item.id)}
                    disabled={markRead.isPending && markRead.variables === item.id}
                  >
                    <Check size={16} aria-hidden="true" />
                    Marcar como leída
                  </button>
                )}
              </li>
            ))}
          </ul>

          {totalPages > 1 && (
            <nav className="notif-pager" aria-label="Paginación de notificaciones">
              <button
                type="button"
                className="btn btn-outline"
                onClick={() => setPage((current) => Math.max(1, current - 1))}
                disabled={page <= 1}
              >
                Anteriores
              </button>
              <span className="notif-page-status" aria-live="polite">
                Página {page} de {totalPages}
              </span>
              <button
                type="button"
                className="btn btn-outline"
                onClick={() => setPage((current) => Math.min(totalPages, current + 1))}
                disabled={page >= totalPages}
              >
                Siguientes
              </button>
            </nav>
          )}
        </>
      )}
    </section>
  );
}
