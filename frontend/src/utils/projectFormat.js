/**
 * Ayudas del formato oficial de proyecto (pedido del cliente, migración 0010) que usa el
 * formulario de registro: integrantes, respuestas Sí/No y las reglas del formulario de inicio
 * de proyectos (las mismas que valida la API).
 */
import { MAX_PROJECT_MONTHS, MIN_PROJECT_MONTHS, durationMonths } from '../constants/projectFormat';

/** Nombres de los investigadores participantes, en el orden en que se escribieron. */
export function participantNames(authors) {
  return (authors || '')
    .split(',')
    .map((name) => name.trim())
    .filter(Boolean);
}

/** Integrantes que se envían a la API: solo si al menos uno tiene rol o institución. */
export function projectMembers(form) {
  const members = participantNames(form.authors).map((name) => {
    const data = form.memberRoles[name] ?? {};
    return { name, role: data.role || null, institution: (data.institution || '').trim() || null };
  });
  return members.some((member) => member.role || member.institution) ? members : null;
}

/** «si» / «no» / vacío del formulario → true / false / null para la API. */
export function yesNo(value) {
  if (value === 'si') return true;
  if (value === 'no') return false;
  return null;
}

/** Reglas del formulario de inicio de proyectos (las mismas que valida la API). */
export function validateProjectFormat(form) {
  const errors = {};
  if (form.startDate && /^\d{4}$/.test(form.year.trim()) && form.startDate.slice(0, 4) !== form.year.trim()) {
    errors.startDate = 'La fecha de inicio debe ser del año de inicio.';
  }
  if (form.startDate && form.endDate) {
    const months = durationMonths(form.startDate, form.endDate);
    if (form.endDate < form.startDate) {
      errors.endDate = 'La fecha de fin no puede ser anterior a la de inicio.';
    } else if (months < MIN_PROJECT_MONTHS || months > MAX_PROJECT_MONTHS) {
      errors.endDate = `El proyecto debe durar entre ${MIN_PROJECT_MONTHS} y ${MAX_PROJECT_MONTHS} meses (ahora: ${months}).`;
    }
  }
  if (form.inNetwork === 'si' && !form.networkDescription.trim()) {
    errors.networkDescription = 'Describe la red a la que está asociado el proyecto.';
  }
  if (form.interculturalApproach === 'si' && !form.interculturalDescription.trim()) {
    errors.interculturalDescription = 'Detalla cómo se incorpora el enfoque intercultural.';
  }
  return errors;
}
