/**
 * Envíos del profesor - HU12 (CA34, CA37) y HU08 (CA23).
 *   GET  /products/mine                     -> sus obras en todos los estados, la más reciente primero
 *   GET  /integrations/orcid/{orcid}/works  -> obras públicas de un perfil ORCID
 *   POST /products/orcid-import             -> guarda las elegidas (origen «orcid», ya verificadas)
 * La importación omite en el backend las obras que ya están registradas (por DOI o por put-code).
 */
import { api } from './api';

export async function getMyProducts() {
  const { data } = await api.get('/products/mine');
  return data;
}

/** Acepta «0000-0002-1825-0097», con o sin «https://orcid.org/», y devuelve solo el identificador. */
export function normalizeOrcid(raw) {
  return (raw ?? '')
    .trim()
    .replace(/^(?:https?:\/\/)?(?:www\.)?orcid\.org\//i, '')
    .replace(/\/+$/, '')
    .toUpperCase();
}

export function isValidOrcid(orcid) {
  return /^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$/.test(orcid);
}

export async function listOrcidWorks(orcid) {
  const { data } = await api.get(`/integrations/orcid/${encodeURIComponent(orcid)}/works`);
  return data;
}

/**
 * `works` son obras de listOrcidWorks con su línea elegida. ORCID no entrega aquí los coautores,
 * así que la obra se guarda con el profesor como autor.
 */
export async function importOrcidWorks(works, authorName) {
  const items = works.map((work) => ({
    external_id: work.put_code,
    title: work.title,
    authors: [authorName],
    year: work.year,
    research_line: work.research_line,
    doi: work.doi || null,
    venue: work.venue || null,
  }));
  const { data } = await api.post('/products/orcid-import', items);
  return data;
}
