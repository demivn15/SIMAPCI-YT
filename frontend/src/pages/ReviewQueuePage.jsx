/**
 * Revisión del consejo - HU12 (CA35, CA36, CA38).
 *
 * El revisor ve las obras registradas a mano que esperan revisión, de la más antigua a la más
 * reciente, y las aprueba o las rechaza con un motivo. La decisión se confirma antes de enviarla
 * porque no se puede deshacer, y es la que envía el aviso al profesor (HU08, CA23). Lo importado
 * de ORCID no pasa por aquí: entra ya verificado (CA34).
 */
import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertCircle, Check, ExternalLink, Inbox, X } from 'lucide-react';
import { getReviewQueue, reviewProduct } from '../services/reviewService';
import { PRODUCT_TYPES } from '../constants/products';

const TYPE_LABELS = Object.fromEntries(PRODUCT_TYPES.map((t) => [t.value, t.label]));

const dateFormatter = new Intl.DateTimeFormat('es-EC', { day: 'numeric', month: 'long', year: 'numeric' });

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '' : dateFormatter.format(date);
}

function decisionError(error) {
  const status = error?.response?.status;
  if (status === 400) return 'Esta obra ya fue revisada por otra persona del consejo. La lista se actualizó.';
  if (status === 403) return 'Su cuenta no tiene permiso para revisar obras.';
  if (status === 404) return 'La obra ya no existe. La lista se actualizó.';
  return 'No se pudo guardar la decisión. Inténtelo de nuevo en unos minutos.';
}

function ReviewItem({ product, onDecide, busy }) {
  const [mode, setMode] = useState(null); // null | 'verificado' | 'rechazado'
  const [reason, setReason] = useState('');
  const reasonId = `reason-${product.id}`;
  const canConfirm = mode === 'verificado' || reason.trim().length > 0;

  return (
    <li className="review-item">
      <div className="review-meta">
        <span>{TYPE_LABELS[product.type] ?? product.type}</span>
        <span>{product.year}</span>
        <span>Registrada el {formatDate(product.created_at)}</span>
      </div>
      <h2 className="review-title">{product.title}</h2>
      <p className="review-authors">{product.authors.join('; ')}</p>
      <dl className="review-facts">
        <div>
          <dt>Línea de investigación</dt>
          <dd>{product.research_line}</dd>
        </div>
        {product.doi && (
          <div>
            <dt>DOI</dt>
            <dd>
              <a href={`https://doi.org/${product.doi}`} target="_blank" rel="noreferrer">
                {product.doi}
                <ExternalLink size={14} aria-hidden="true" />
              </a>
            </dd>
          </div>
        )}
        {product.project_code && (
          <div>
            <dt>Código del proyecto</dt>
            <dd>{product.project_code}</dd>
          </div>
        )}
        {product.venue && (
          <div>
            <dt>Revista o evento</dt>
            <dd>{product.venue}</dd>
          </div>
        )}
      </dl>
      {product.abstract && <p className="review-abstract">{product.abstract}</p>}

      {mode === null ? (
        <div className="review-actions">
          <button type="button" className="btn btn-primary" onClick={() => setMode('verificado')} disabled={busy}>
            <Check size={16} aria-hidden="true" />
            Aprobar
          </button>
          <button type="button" className="btn btn-outline" onClick={() => setMode('rechazado')} disabled={busy}>
            <X size={16} aria-hidden="true" />
            Rechazar
          </button>
        </div>
      ) : (
        <form
          className="review-confirm"
          onSubmit={(event) => {
            event.preventDefault();
            if (canConfirm) onDecide(product, { decision: mode, reason });
          }}
        >
          {mode === 'rechazado' ? (
            <>
              <label className="field-label" htmlFor={reasonId}>
                Motivo del rechazo (el profesor lo verá en su aviso)
              </label>
              <textarea
                id={reasonId}
                className="field-input"
                rows={3}
                maxLength={1000}
                value={reason}
                onChange={(event) => setReason(event.target.value)}
                required
              />
            </>
          ) : (
            <p>La obra pasará al catálogo público y el profesor recibirá el aviso. No se puede deshacer.</p>
          )}
          <div className="review-actions">
            <button type="submit" className="btn btn-primary" disabled={busy || !canConfirm}>
              {mode === 'verificado' ? 'Confirmar aprobación' : 'Confirmar rechazo'}
            </button>
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => {
                setMode(null);
                setReason('');
              }}
              disabled={busy}
            >
              Cancelar
            </button>
          </div>
        </form>
      )}
    </li>
  );
}

export default function ReviewQueuePage() {
  const queryClient = useQueryClient();
  const [result, setResult] = useState(null); // { kind: 'success' | 'error', text }

  const { data, isPending, isError, refetch } = useQuery({
    queryKey: ['review-queue'],
    queryFn: getReviewQueue,
  });

  const decide = useMutation({
    mutationFn: ({ product, decision }) => reviewProduct(product.id, decision),
    onSuccess: (_saved, { product, decision }) => {
      setResult({
        kind: 'success',
        text:
          decision.decision === 'verificado'
            ? `Se aprobó «${product.title}». El profesor recibirá el aviso.`
            : `Se rechazó «${product.title}». El profesor recibirá el aviso con el motivo.`,
      });
    },
    onError: (error) => setResult({ kind: 'error', text: decisionError(error) }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['review-queue'] }),
  });

  const items = data ?? [];

  return (
    <section aria-labelledby="review-title">
      <p className="greeting">Consejo</p>
      <h1 id="review-title" className="display page-title">
        Revisión de obras
      </h1>
      <p className="review-intro">
        Obras registradas a mano que esperan la revisión del consejo, de la más antigua a la más reciente.
        Lo importado de ORCID entra ya verificado y no aparece aquí.
      </p>

      {result && (
        <div className={result.kind === 'success' ? 'notice-success' : 'notice notice-error'} role="status">
          {result.kind === 'error' && <AlertCircle size={18} aria-hidden="true" />}
          <span>{result.text}</span>
        </div>
      )}

      {isPending ? (
        <div className="notif-state" role="status">
          <div className="spinner" aria-hidden="true" />
          <p>Cargando obras pendientes…</p>
        </div>
      ) : isError ? (
        <div className="notice notice-error" role="alert">
          <AlertCircle size={18} aria-hidden="true" />
          <span>
            No se pudo cargar la lista.{' '}
            <button type="button" className="link-button" onClick={() => refetch()}>
              Reintentar
            </button>
          </span>
        </div>
      ) : items.length === 0 ? (
        <div className="notif-state" role="status">
          <Inbox size={40} aria-hidden="true" className="notif-empty-icon" />
          <p>No hay obras pendientes de revisión.</p>
        </div>
      ) : (
        <>
          <p className="notif-counter" aria-live="polite">
            {items.length === 1 ? '1 obra pendiente.' : `${items.length} obras pendientes.`}
          </p>
          <ul className="review-list">
            {items.map((product) => (
              <ReviewItem
                key={product.id}
                product={product}
                busy={decide.isPending}
                onDecide={(target, decision) => decide.mutate({ product: target, decision })}
              />
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
