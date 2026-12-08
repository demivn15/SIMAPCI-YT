/**
 * Servicio de notificaciones del profesor - HU08.
 * Consume las rutas con sesión del backend (app/api/v1/notifications.py):
 *   GET   /notifications          -> { unread, total, items[] }
 *   PATCH /notifications/{id}/read -> la notificación actualizada
 * El dueño sale del token de sesión, nunca de un parámetro: solo se ven las propias (CA24).
 */
import { api } from './api';

export const NOTIFICATIONS_PAGE_SIZE = 10;

export async function listNotifications({
  onlyUnread = false,
  page = 1,
  pageSize = NOTIFICATIONS_PAGE_SIZE,
} = {}) {
  const params = {
    only_unread: onlyUnread,
    limit: pageSize,
    offset: (page - 1) * pageSize,
  };

  const { data } = await api.get('/notifications', { params });

  return {
    unread: data.unread,
    total: data.total,
    items: data.items,
    page,
    pageSize,
  };
}

/** Marca una notificación propia como leída; devuelve la notificación actualizada. */
export async function markNotificationRead(id) {
  const { data } = await api.patch(`/notifications/${encodeURIComponent(id)}/read`);
  return data;
}
