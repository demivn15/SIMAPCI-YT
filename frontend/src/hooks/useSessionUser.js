/**
 * Usuario con sesión, leído de la caché que llena AuthProvider (clave ['authUser']).
 *
 * Para pantallas públicas que solo agregan algo cuando hay sesión (cambiar la línea de una obra,
 * el enlace a «Comparar docentes» del decano). No usa useAuth porque esas pantallas también se
 * muestran sin AuthProvider (pruebas): sin sesión simplemente no hay usuario. `enabled: false`
 * evita pedir /auth/me desde aquí; de eso se encarga AuthProvider.
 */
import { useQuery } from '@tanstack/react-query';

export const ROLE_DEAN = 'dean';

export default function useSessionUser() {
  const { data } = useQuery({ queryKey: ['authUser'], enabled: false });
  return data ?? null;
}
