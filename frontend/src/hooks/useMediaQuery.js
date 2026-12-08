/**
 * useMediaQuery - indica si una media query CSS se cumple ahora mismo y se actualiza cuando cambia
 * (al redimensionar o girar la pantalla). Se usa para adaptar los gráficos a móvil y escritorio
 * (T-HU10-02, PGPCECMC-78), ajustando en JS lo que el CSS no puede, como la densidad de etiquetas
 * del eje de un gráfico. En un entorno sin `matchMedia` devuelve false y no se suscribe a nada.
 *
 * Usa useSyncExternalStore: la fuente de la verdad es el propio matchMedia del navegador, así que
 * no hay estado que se desincronice ni setState dentro de un efecto.
 */
import { useCallback, useSyncExternalStore } from 'react';

const hasMatchMedia = () => typeof window !== 'undefined' && typeof window.matchMedia === 'function';

export default function useMediaQuery(query) {
  const subscribe = useCallback(
    (onStoreChange) => {
      if (!hasMatchMedia()) return () => {};
      const mql = window.matchMedia(query);
      // addEventListener es lo moderno; addListener es el respaldo para Safari antiguo.
      if (mql.addEventListener) mql.addEventListener('change', onStoreChange);
      else mql.addListener(onStoreChange);
      return () => {
        if (mql.removeEventListener) mql.removeEventListener('change', onStoreChange);
        else mql.removeListener(onStoreChange);
      };
    },
    [query],
  );

  const getSnapshot = () => (hasMatchMedia() ? window.matchMedia(query).matches : false);
  const getServerSnapshot = () => false;

  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}
