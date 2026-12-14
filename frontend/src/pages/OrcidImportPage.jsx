/**
 * Importar desde ORCID - HU12 (CA34, CA37).
 *
 * El profesor escribe su ORCID iD, ve las obras públicas de su perfil, elige cuáles importar y la
 * línea de investigación de cada una. Lo importado entra ya verificado (CA34) y el backend omite
 * lo que ya está registrado, por DOI o por put-code (CA37). Una obra sin año en ORCID no se puede
 * importar: hay que registrarla a mano.
 */
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation } from '@tanstack/react-query';
import { AlertCircle, DownloadCloud, Search } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { RESEARCH_LINES } from '../constants/products';
import { importOrcidWorks, isValidOrcid, listOrcidWorks, normalizeOrcid } from '../services/submissionService';

function searchError(error) {
  const status = error?.response?.status;
  if (status === 400) return 'Ese ORCID iD no es válido. Revisa los 16 dígitos y el último carácter.';
  if (status === 404) return 'No existe un perfil ORCID con ese identificador.';
  if (status === 503) return 'El servicio de ORCID no responde. Inténtalo de nuevo en unos minutos.';
  return 'No se pudieron consultar tus obras en ORCID. Inténtalo de nuevo.';
}

function importError(error) {
  const status = error?.response?.status;
  if (status === 422) return 'Alguna obra tiene datos que no se pueden guardar (por ejemplo, un año fuera de rango).';
  if (status === 409) return 'Alguna obra ya está registrada. Vuelve a buscar y quítala de la selección.';
  return 'No se pudo completar la importación. Inténtalo de nuevo.';
}

export default function OrcidImportPage() {
  const { user } = useAuth();
  const [orcidInput, setOrcidInput] = useState('');
  const [inputError, setInputError] = useState('');
  const [works, setWorks] = useState(null); // [{ ...obra, selected, research_line }]
  const [allLines, setAllLines] = useState('');
  const [summary, setSummary] = useState(null);

  const search = useMutation({
    mutationFn: listOrcidWorks,
    onSuccess: (found) => {
      setSummary(null);
      setWorks(found.map((work) => ({ ...work, selected: Boolean(work.year), research_line: '' })));
    },
  });

  const importMutation = useMutation({
    mutationFn: (chosen) => importOrcidWorks(chosen, user?.name ?? ''),
    onSuccess: (created, chosen) => {
      setSummary({ imported: created.length, skipped: chosen.length - created.length });
      setWorks(null);
    },
  });

  const submitSearch = (event) => {
    event.preventDefault();
    const orcid = normalizeOrcid(orcidInput);
    if (!isValidOrcid(orcid)) {
      setInputError('Escribe tu ORCID iD con la forma 0000-0000-0000-0000.');
      return;
    }
    setInputError('');
    search.mutate(orcid);
  };

  const update = (index, changes) =>
    setWorks((current) => current.map((work, i) => (i === index ? { ...work, ...changes } : work)));

  const applyLineToAll = (line) => {
    setAllLines(line);
    setWorks((current) => current.map((work) => ({ ...work, research_line: line })));
  };

  const chosen = (works ?? []).filter((work) => work.selected);
  const missingLine = chosen.some((work) => !work.research_line);

  return (
    <section aria-labelledby="orcid-title">
      <p className="greeting">Mi panel</p>
      <h1 id="orcid-title" className="display page-title">
        Importar desde ORCID
      </h1>
      <p className="review-intro">
        Trae las obras públicas de tu perfil ORCID. Entran ya verificadas al catálogo y se omiten las que ya
        están registradas. ORCID no entrega aquí los coautores: cada obra se guarda contigo como autor.
      </p>

      <form className="orcid-search" onSubmit={submitSearch} noValidate>
        <label className="field-label" htmlFor="orcid-id">
          Tu ORCID iD
        </label>
        <div className="orcid-search-row">
          <input
            id="orcid-id"
            className="field-input"
            placeholder="0000-0002-1825-0097"
            value={orcidInput}
            onChange={(event) => setOrcidInput(event.target.value)}
            aria-invalid={inputError ? 'true' : undefined}
            aria-describedby={inputError ? 'orcid-id-error' : undefined}
          />
          <button type="submit" className="btn btn-primary" disabled={search.isPending}>
            <Search size={16} aria-hidden="true" />
            {search.isPending ? 'Buscando…' : 'Buscar obras'}
          </button>
        </div>
        {inputError && (
          <p id="orcid-id-error" className="field-error">
            {inputError}
          </p>
        )}
      </form>

      {search.isError && (
        <div className="notice notice-error" role="alert">
          <AlertCircle size={18} aria-hidden="true" />
          <span>{searchError(search.error)}</span>
        </div>
      )}

      {summary && (
        <div className="notice-success" role="status">
          {summary.imported === 1 ? 'Se importó 1 obra.' : `Se importaron ${summary.imported} obras.`}
          {summary.skipped > 0 &&
            ` ${summary.skipped === 1 ? '1 ya estaba registrada y se omitió.' : `${summary.skipped} ya estaban registradas y se omitieron.`}`}{' '}
          <Link to="/mis-envios">Ver mis envíos</Link>
        </div>
      )}

      {works && works.length === 0 && (
        <p className="notif-state" role="status">
          Tu perfil ORCID no tiene obras públicas.
        </p>
      )}

      {works && works.length > 0 && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (chosen.length > 0 && !missingLine) importMutation.mutate(chosen);
          }}
        >
          <div className="orcid-all-lines">
            <label className="field-label" htmlFor="orcid-all-lines">
              Línea de investigación para todas
            </label>
            <select
              id="orcid-all-lines"
              className="field-input"
              value={allLines}
              onChange={(event) => applyLineToAll(event.target.value)}
            >
              <option value="">Elegir…</option>
              {RESEARCH_LINES.map((line) => (
                <option key={line} value={line}>
                  {line}
                </option>
              ))}
            </select>
          </div>

          <ul className="orcid-list">
            {works.map((work, index) => {
              const id = `orcid-work-${index}`;
              return (
                <li key={work.put_code ?? index} className={`orcid-item${work.year ? '' : ' is-disabled'}`}>
                  <input
                    id={id}
                    type="checkbox"
                    checked={work.selected}
                    disabled={!work.year}
                    onChange={(event) => update(index, { selected: event.target.checked })}
                  />
                  <div className="orcid-item-body">
                    <label htmlFor={id} className="orcid-item-title">
                      {work.title}
                    </label>
                    <p className="submission-meta">
                      {[work.year ?? 'Sin año en ORCID: regístrala a mano', work.venue, work.doi && `DOI ${work.doi}`]
                        .filter(Boolean)
                        .join(' · ')}
                    </p>
                    {work.selected && (
                      <select
                        className="field-input orcid-item-line"
                        aria-label={`Línea de investigación de «${work.title}»`}
                        value={work.research_line}
                        onChange={(event) => update(index, { research_line: event.target.value })}
                        required
                      >
                        <option value="">Elegir línea…</option>
                        {RESEARCH_LINES.map((line) => (
                          <option key={line} value={line}>
                            {line}
                          </option>
                        ))}
                      </select>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>

          {importMutation.isError && (
            <div className="notice notice-error" role="alert">
              <AlertCircle size={18} aria-hidden="true" />
              <span>{importError(importMutation.error)}</span>
            </div>
          )}
          {missingLine && <p className="field-hint">Elige la línea de investigación de cada obra seleccionada.</p>}
          <button
            type="submit"
            className="btn btn-primary"
            disabled={chosen.length === 0 || missingLine || importMutation.isPending}
          >
            <DownloadCloud size={16} aria-hidden="true" />
            {importMutation.isPending
              ? 'Importando…'
              : chosen.length === 1
                ? 'Importar 1 obra'
                : `Importar ${chosen.length} obras`}
          </button>
        </form>
      )}
    </section>
  );
}
