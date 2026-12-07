/**
 * Inicio: la Escuela en cifras - HU09 (por profesor) y HU10 (evolución de la Escuela).
 * Lee los agregados de /api/v1/metrics/*, calculados sobre el catálogo verificado, con los
 * filtros comunes del análisis (en la URL). La red de coautoría y la tabla completa por profesor
 * viven en las pestañas Colaboraciones y Docentes; aquí va el resumen por profesor (T-HU09-05).
 *
 * Orden de la página: el título con los indicadores principales justo debajo, luego los filtros
 * y el resto de gráficos; la nota de fuente y fecha de corte va al final.
 */
import { useQueries } from '@tanstack/react-query';
import AnalysisFilters from '../components/analysis/AnalysisFilters';
import { ErrorState, LoadingState, SourceNote } from '../components/analysis/QueryState';
import IndicatorStrip from '../components/metrics/IndicatorStrip';
import TimelineChart from '../components/metrics/TimelineChart';
import CitationsChart from '../components/metrics/CitationsChart';
import ContributionTypesChart from '../components/metrics/ContributionTypesChart';
import ResearchLinesChart from '../components/metrics/ResearchLinesChart';
import ExternalCollaboration from '../components/metrics/ExternalCollaboration';
import ProfessorsSummary from '../components/metrics/ProfessorsSummary';
import useAnalysisFilters from '../hooks/useAnalysisFilters';
import {
  getCollaborationMetrics,
  getMetricsOverview,
  getMetricsTimeline,
  getProfessorMetrics,
} from '../services/metricsService';

export default function PublicMetricsPage() {
  const { filters, apiParams, setFilters, resetFilters, options } = useAnalysisFilters();
  const [overview, timeline, collaboration, professors] = useQueries({
    queries: [
      { queryKey: ['metrics', 'overview', apiParams], queryFn: () => getMetricsOverview(apiParams) },
      { queryKey: ['metrics', 'timeline', apiParams], queryFn: () => getMetricsTimeline(apiParams) },
      { queryKey: ['metrics', 'collaboration', apiParams], queryFn: () => getCollaborationMetrics(apiParams) },
      // HU09 (CA25): publicaciones, citas e índice h por profesor en el inicio.
      { queryKey: ['metrics', 'professors', apiParams], queryFn: () => getProfessorMetrics(apiParams) },
    ],
  });
  const all = [overview, timeline, collaboration, professors];
  const isLoading = all.some((query) => query.isPending);
  const failed = all.filter((query) => query.isError);
  const ready = !isLoading && failed.length === 0;

  return (
    <>
      <header className="catalog-intro metrics-intro">
        <h1 className="display">La Escuela en cifras</h1>
      </header>

      {/* Los indicadores principales, justo debajo del título */}
      {ready && (
        <div className="metrics-headline">
          <IndicatorStrip overview={overview.data} />
        </div>
      )}

      <AnalysisFilters filters={filters} options={options} onChange={setFilters} onReset={resetFilters} />

      {isLoading && <LoadingState>Calculando métricas…</LoadingState>}

      {!isLoading && failed.length > 0 && (
        <ErrorState queries={failed}>No se pudieron cargar las métricas. Revise su conexión e inténtelo de nuevo.</ErrorState>
      )}

      {ready && (
        <div className="metrics-body">
          <ProfessorsSummary professors={professors.data} />
          <TimelineChart timeline={timeline.data} />
          <div className="metrics-columns">
            <CitationsChart timeline={timeline.data} />
            <ContributionTypesChart types={overview.data.contribution_types} />
          </div>
          <div className="metrics-columns">
            <ResearchLinesChart lines={overview.data.research_lines} />
            <ExternalCollaboration
              countries={collaboration.data.countries}
              institutions={collaboration.data.institutions}
            />
          </div>
        </div>
      )}

      {/* Fuente de los datos y fecha de corte, al final de la página */}
      {ready && (
        <footer className="metrics-source-note">
          <SourceNote overview={overview.data} />
        </footer>
      )}
    </>
  );
}
