/**
 * Campos del formulario oficial de registro de inicio de proyectos de la Dirección de
 * Investigación (pedido del cliente, migración 0010): director, grupo de investigación,
 * fechas de inicio y fin (de 6 a 24 meses), red, enfoque intercultural, campo CINE e
 * integrantes con su rol.
 *
 * Todos son opcionales, como el resto de los campos pedidos por el cliente, así que el registro
 * de antes sigue funcionando. Los integrantes son los investigadores participantes que ya se
 * escribieron arriba: aquí solo se les asigna rol e institución. No se pide cédula ni correo,
 * porque el detalle del proyecto es público.
 */
import {
  CINE_FIELDS,
  MAX_PROJECT_MONTHS,
  MIN_PROJECT_MONTHS,
  PROJECT_MEMBER_ROLES,
  RESEARCH_GROUPS,
  durationMonths,
} from '../../constants/projectFormat';
import { participantNames } from '../../utils/projectFormat';

const labelClass = 'field-label';

function FieldError({ id, message }) {
  if (!message) return null;
  return (
    <p id={id} className="field-error">
      {message}
    </p>
  );
}

function YesNoSelect({ fieldProps, name, disabled }) {
  return (
    <select {...fieldProps(name)} disabled={disabled}>
      <option value="">Sin especificar</option>
      <option value="si">Sí</option>
      <option value="no">No</option>
    </select>
  );
}

export default function ProjectFormatFields({ form, setField, fieldProps, errors, disabled }) {
  const months = durationMonths(form.startDate, form.endDate);
  const names = participantNames(form.authors);

  // La fecha de inicio define el año de inicio, así los dos no se contradicen.
  const changeStartDate = (event) => {
    const value = event.target.value;
    setField('startDate', value);
    if (/^\d{4}-/.test(value)) setField('year', value.slice(0, 4));
  };

  const changeMember = (name, key, value) => {
    const current = form.memberRoles[name] ?? {};
    setField('memberRoles', { ...form.memberRoles, [name]: { ...current, [key]: value } });
  };

  return (
    <>
      <div className="grid-2">
        <div>
          <label htmlFor="principalInvestigator" className={labelClass}>
            Director del proyecto
          </label>
          <input {...fieldProps('principalInvestigator')} type="text" maxLength={255} />
        </div>
        <div>
          <label htmlFor="researchGroup" className={labelClass}>
            Grupo de investigación
          </label>
          <select {...fieldProps('researchGroup')} disabled={disabled}>
            <option value="">No está asociado a un grupo</option>
            {RESEARCH_GROUPS.map((group) => (
              <option key={group} value={group}>
                {group}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid-2">
        <div>
          <label htmlFor="startDate" className={labelClass}>
            Fecha de inicio
          </label>
          <input {...fieldProps('startDate')} onChange={changeStartDate} type="date" />
          <FieldError id="startDate-error" message={errors.startDate} />
        </div>
        <div>
          <label htmlFor="endDate" className={labelClass}>
            Fecha de fin prevista
          </label>
          <input {...fieldProps('endDate')} type="date" />
          <FieldError id="endDate-error" message={errors.endDate} />
        </div>
      </div>
      <p className="field-hint" aria-live="polite">
        {months === null
          ? `Tiempo de ejecución: de ${MIN_PROJECT_MONTHS} a ${MAX_PROJECT_MONTHS} meses.`
          : `Duración del proyecto: ${months} ${months === 1 ? 'mes' : 'meses'}.`}
      </p>

      <div className="grid-2">
        <div>
          <label htmlFor="inNetwork" className={labelClass}>
            ¿Está asociado a una red?
          </label>
          <YesNoSelect fieldProps={fieldProps} name="inNetwork" disabled={disabled} />
        </div>
        <div>
          <label htmlFor="interculturalApproach" className={labelClass}>
            ¿Incorpora un enfoque intercultural?
          </label>
          <YesNoSelect fieldProps={fieldProps} name="interculturalApproach" disabled={disabled} />
        </div>
      </div>
      {form.inNetwork === 'si' && (
        <div>
          <label htmlFor="networkDescription" className={labelClass}>
            Describe la red (nacional o internacional) *
          </label>
          <textarea {...fieldProps('networkDescription')} rows={2} maxLength={2000} />
          <FieldError id="networkDescription-error" message={errors.networkDescription} />
        </div>
      )}
      {form.interculturalApproach === 'si' && (
        <div>
          <label htmlFor="interculturalDescription" className={labelClass}>
            Detalla el enfoque intercultural *
          </label>
          <p className="field-hint" id="interculturalDescription-hint">
            Cómo se articulan los conocimientos tradicionales y saberes ancestrales, o si participan pueblos o
            nacionalidades indígenas, afroecuatorianos o montubios.
          </p>
          <textarea
            {...fieldProps('interculturalDescription')}
            rows={3}
            maxLength={2000}
            aria-describedby={['interculturalDescription-hint', errors.interculturalDescription && 'interculturalDescription-error']
              .filter(Boolean)
              .join(' ')}
          />
          <FieldError id="interculturalDescription-error" message={errors.interculturalDescription} />
        </div>
      )}

      <div>
        <label htmlFor="cineField" className={labelClass}>
          Campo detallado (CINE)
        </label>
        <select {...fieldProps('cineField')} disabled={disabled}>
          <option value="">Sin especificar</option>
          {CINE_FIELDS.map((field) => (
            <option key={field} value={field}>
              {field}
            </option>
          ))}
        </select>
      </div>

      {names.length > 0 && (
        <fieldset className="project-members">
          <legend className={labelClass}>Integrantes del proyecto</legend>
          <p className="field-hint">Rol e institución de cada investigador participante.</p>
          {names.map((name, index) => (
            <div key={`${name}-${index}`} className="project-member">
              <span className="project-member-name">{name}</span>
              <select
                className="field-input"
                aria-label={`Rol de ${name}`}
                value={form.memberRoles[name]?.role ?? ''}
                onChange={(event) => changeMember(name, 'role', event.target.value)}
                disabled={disabled}
              >
                <option value="">Rol sin especificar</option>
                {PROJECT_MEMBER_ROLES.map((role) => (
                  <option key={role} value={role}>
                    {role}
                  </option>
                ))}
              </select>
              <input
                className="field-input"
                type="text"
                maxLength={255}
                aria-label={`Institución de ${name}`}
                placeholder="Institución"
                value={form.memberRoles[name]?.institution ?? ''}
                onChange={(event) => changeMember(name, 'institution', event.target.value)}
                readOnly={disabled}
              />
            </div>
          ))}
        </fieldset>
      )}
    </>
  );
}
