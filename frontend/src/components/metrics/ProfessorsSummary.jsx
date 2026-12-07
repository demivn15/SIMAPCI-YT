/**
 * Métricas por profesor en el inicio del sistema - HU09, T-HU09-05 (PGPCECMC-75). CA25 y CA27.
 *
 * Cada profesor de la Escuela con su número de publicaciones, citas e índice h. Los que no tienen
 * obras aparecen en cero (CA27). La tabla completa, con cuartiles y red, está en Docentes.
 */
import { Link } from 'react-router-dom';
import { displayName, formatNumber } from '../../utils/metricsFormat';

export default function ProfessorsSummary({ professors }) {
  const withoutWorks = professors.filter((row) => row.products === 0).length;

  return (
    <section className="metrics-section" aria-labelledby="metrics-professors-summary-title">
      <div className="metrics-section-head">
        <div>
          <h2 id="metrics-professors-summary-title">Métricas por profesor</h2>
          <p>
            {formatNumber(professors.length)} profesores. Una obra en coautoría cuenta para cada profesor que la firma;
            el índice h usa las citas conocidas.
            {withoutWorks > 0 && ` ${formatNumber(withoutWorks)} sin obras registradas aparecen en cero.`}
          </p>
        </div>
        <Link to="/docentes" className="btn btn-outline">
          Ver el detalle en Docentes
        </Link>
      </div>
      <div className="metrics-table-wrap metrics-summary-scroll">
        <table className="metrics-table">
          <thead>
            <tr>
              <th scope="col">Profesor</th>
              <th scope="col" className="is-numeric">
                Publicaciones
              </th>
              <th scope="col" className="is-numeric">
                Citas
              </th>
              <th scope="col" className="is-numeric">
                Índice h
              </th>
            </tr>
          </thead>
          <tbody>
            {professors.map((row) => (
              <tr key={row.id}>
                <th scope="row">
                  {row.products > 0 ? (
                    <Link to={`/docentes/${row.id}`} className="metrics-professor network-person-link">
                      {displayName(row.full_name)}
                    </Link>
                  ) : (
                    <span className="metrics-professor">{displayName(row.full_name)}</span>
                  )}
                </th>
                <td className="is-numeric">{formatNumber(row.products)}</td>
                <td className="is-numeric">{formatNumber(row.citations)}</td>
                <td className="is-numeric is-strong">{formatNumber(row.h_index)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
