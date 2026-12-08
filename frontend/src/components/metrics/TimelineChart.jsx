/**
 * Evolución anual de la producción, apilada por cuartil SJR - HU10 (CA28).
 * Por defecto muestra desde 2010; el resto de la serie queda a un clic.
 *
 * Diseño responsive (T-HU10-02, PGPCECMC-78): en escritorio el gráfico se ve amplio; en móvil se
 * compacta -el CSS apila la cabecera y baja el alto, y aquí se afinan las etiquetas del eje (menos
 * densas, fuente menor) para que no se amontonen en una pantalla estrecha-.
 */
import { useMemo, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import useMediaQuery from '../../hooks/useMediaQuery';
import { QUARTILE_SERIES, formatNumber } from '../../utils/metricsFormat';

const RECENT_FROM = 2010;
// El mismo corte que usa el CSS de metrics.css para las pantallas estrechas.
const MOBILE_QUERY = '(max-width: 640px)';

function TimelineTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  const total = payload.reduce((sum, item) => sum + (item.value || 0), 0);
  return (
    <div className="metrics-tooltip">
      <strong>
        {label}: {formatNumber(total)} {total === 1 ? 'publicación' : 'publicaciones'}
      </strong>
      <ul>
        {[...payload].reverse().map((item) =>
          item.value ? (
            <li key={item.dataKey}>
              <span className="metrics-swatch" style={{ background: item.color }} aria-hidden="true" />
              {item.name}: {formatNumber(item.value)}
            </li>
          ) : null,
        )}
      </ul>
    </div>
  );
}

export default function TimelineChart({ timeline }) {
  const [showAll, setShowAll] = useState(false);
  const isMobile = useMediaQuery(MOBILE_QUERY);
  const data = useMemo(
    () => (showAll ? timeline : timeline.filter((point) => point.year >= RECENT_FROM)),
    [timeline, showAll],
  );
  const hasOlder = timeline.some((point) => point.year < RECENT_FROM);
  const tickFontSize = isMobile ? 11 : 13;

  return (
    <section className="metrics-section" aria-labelledby="metrics-timeline-title">
      <div className="metrics-section-head">
        <div>
          <h2 id="metrics-timeline-title">Publicaciones por año</h2>
          <p>Cada barra se divide según el cuartil SJR de la revista o congreso donde se publicó.</p>
        </div>
        {hasOlder && (
          <div className="metrics-toggle" role="group" aria-label="Periodo del gráfico">
            <button type="button" aria-pressed={!showAll} onClick={() => setShowAll(false)}>
              Desde {RECENT_FROM}
            </button>
            <button type="button" aria-pressed={showAll} onClick={() => setShowAll(true)}>
              Toda la serie
            </button>
          </div>
        )}
      </div>
      <div
        className="metrics-chart metrics-chart-tall"
        data-variant={isMobile ? 'mobile' : 'desktop'}
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: isMobile ? 4 : 8, bottom: 0, left: isMobile ? -18 : -12 }}>
            <CartesianGrid stroke="#e5e1dc" vertical={false} />
            <XAxis
              dataKey="year"
              tickLine={false}
              axisLine={{ stroke: '#cfc9c2' }}
              tick={{ fill: '#64615e', fontSize: tickFontSize }}
              interval="preserveStartEnd"
              minTickGap={isMobile ? 18 : 6}
            />
            <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: '#64615e', fontSize: tickFontSize }} />
            <Tooltip content={<TimelineTooltip />} cursor={{ fill: 'rgba(130, 48, 42, 0.06)' }} />
            <Legend
              iconType="square"
              wrapperStyle={{ fontSize: isMobile ? 12 : 14, paddingTop: 8 }}
              formatter={(value) => <span className="metrics-legend-text">{value}</span>}
            />
            {QUARTILE_SERIES.map((series) => (
              <Bar
                key={series.key}
                dataKey={series.key}
                name={series.label}
                stackId="year"
                fill={series.color}
                isAnimationActive={false}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}
