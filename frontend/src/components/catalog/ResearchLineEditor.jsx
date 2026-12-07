/**
 * Línea de investigación de una obra publicada, con la opción de cambiarla (pedido del cliente).
 *
 * Las obras de la base consolidada sin línea en el Excel quedan «Por clasificar». Un autor de la
 * obra (o el Revisor) puede escribirla aquí: una línea oficial u «Otra» con texto libre, igual que
 * en el registro. Solo cambia ese campo. Sin sesión, o si la persona no es autora, solo se ve la
 * línea; el permiso lo decide el backend (GET /products/{id}/research-line).
 */
import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Pencil } from 'lucide-react';
import { OTHER_RESEARCH_LINE, RESEARCH_LINES } from '../../constants/products';
import useSessionUser from '../../hooks/useSessionUser';
import { getResearchLinePermission, updateResearchLine } from '../../services/catalogService';

const EDITOR_ROLES = ['professor', 'dean', 'reviewer'];

function initialChoice(line) {
  return RESEARCH_LINES.includes(line) ? { line, other: '' } : { line: OTHER_RESEARCH_LINE, other: '' };
}

export default function ResearchLineEditor({ product }) {
  const sessionUser = useSessionUser();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [choice, setChoice] = useState(() => initialChoice(product.research_line));
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);

  const canAsk = EDITOR_ROLES.includes(sessionUser?.role);
  const permission = useQuery({
    queryKey: ['researchLinePermission', product.id],
    queryFn: () => getResearchLinePermission(product.id),
    enabled: canAsk,
    retry: false,
  });

  const mutation = useMutation({
    mutationFn: () => updateResearchLine(product.id, { researchLine: choice.line, researchLineOther: choice.other.trim() }),
    onSuccess: (updated) => {
      queryClient.setQueryData(['publicProduct', product.id], (previous) => ({ ...previous, ...updated }));
      // El catálogo, sus filtros y las estadísticas cuentan por línea: se vuelven a pedir.
      queryClient.invalidateQueries({ queryKey: ['publicProducts'] });
      queryClient.invalidateQueries({ queryKey: ['metrics'] });
      setEditing(false);
      setSaved(true);
    },
    onError: (err) => {
      const status = err?.response?.status;
      setError(
        status === 403
          ? 'Solo un autor de la obra o el Revisor puede cambiar su línea.'
          : status === 422
            ? 'La línea no es válida. Elige una línea oficial o escribe la otra.'
            : 'No se pudo guardar la línea. Inténtalo de nuevo.',
      );
    },
  });

  const startEditing = () => {
    setChoice(initialChoice(product.research_line));
    setError('');
    setSaved(false);
    setEditing(true);
  };

  const submit = (event) => {
    event.preventDefault();
    if (choice.line === OTHER_RESEARCH_LINE && !choice.other.trim()) {
      setError('Escribe la línea de investigación.');
      return;
    }
    setError('');
    mutation.mutate();
  };

  if (!editing) {
    return (
      <>
        {product.research_line}
        {permission.data?.editable && (
          <button type="button" className="btn btn-outline line-edit-button" onClick={startEditing}>
            <Pencil size={14} aria-hidden="true" />
            Cambiar línea
          </button>
        )}
        {saved && (
          <span role="status" className="line-edit-saved">
            Línea actualizada.
          </span>
        )}
      </>
    );
  }

  return (
    <form className="line-edit-form" onSubmit={submit} noValidate aria-busy={mutation.isPending}>
      <label htmlFor="new-research-line" className="field-label">
        Nueva línea de investigación
      </label>
      <select
        id="new-research-line"
        className="field-input"
        value={choice.line}
        onChange={(event) => setChoice({ line: event.target.value, other: '' })}
      >
        {RESEARCH_LINES.map((line) => (
          <option key={line} value={line}>
            {line}
          </option>
        ))}
        <option value={OTHER_RESEARCH_LINE}>Otra (escribir)</option>
      </select>
      {choice.line === OTHER_RESEARCH_LINE && (
        <>
          <label htmlFor="new-research-line-other" className="field-label">
            Escribe la otra línea
          </label>
          <input
            id="new-research-line-other"
            className="field-input"
            type="text"
            maxLength={255}
            value={choice.other}
            onChange={(event) => setChoice((previous) => ({ ...previous, other: event.target.value }))}
            placeholder="p. ej., Bioinformática"
          />
        </>
      )}
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}
      <div className="line-edit-actions">
        <button type="button" className="btn btn-outline" onClick={() => setEditing(false)}>
          Cancelar
        </button>
        <button type="submit" className="btn btn-primary" aria-disabled={mutation.isPending}>
          {mutation.isPending ? 'Guardando...' : 'Guardar línea'}
        </button>
      </div>
    </form>
  );
}
