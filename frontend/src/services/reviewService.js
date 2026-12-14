/**
 * Revisión del consejo - HU12 (CA35, CA36, CA38) y HU08 (CA23).
 * Consume las rutas del revisor (app/api/v1/products.py):
 *   GET   /products/review-queue        -> obras pendientes («cargado»), de la más antigua a la más reciente
 *   PATCH /products/{id}/review         -> { decision: 'verificado' | 'rechazado', reason }
 * La decisión es la que envía el aviso al profesor; al rechazar, el motivo es obligatorio.
 */
import { api } from './api';

export async function getReviewQueue() {
  const { data } = await api.get('/products/review-queue');
  return data;
}

export async function reviewProduct(productId, { decision, reason }) {
  const body = decision === 'rechazado' ? { decision, reason: reason.trim() } : { decision };
  const { data } = await api.patch(`/products/${encodeURIComponent(productId)}/review`, body);
  return data;
}
