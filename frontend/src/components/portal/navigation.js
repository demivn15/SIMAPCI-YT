/**
 * Pestañas del portal (PortalLayout). Las públicas son iguales para el visitante y el profesor;
 * el profesor ve además «Mi panel». Las tres primeras públicas van en la barra inferior móvil.
 * El decano ve lo del profesor y además «Comparar docentes», que solo es suya (pedido del cliente).
 * El Revisor del consejo ve «Revisión» (HU12) y las pestañas públicas.
 */
import {
  Bell,
  BookOpen,
  ClipboardCheck,
  FileStack,
  GitCompareArrows,
  HelpCircle,
  Home,
  LayoutDashboard,
  Network,
  Users,
} from 'lucide-react';

export const BRAND_NAME = 'SIMAPCI';

export const ROLE_LABELS = { professor: 'Profesor', reviewer: 'Revisor', dean: 'Decano' };

export const PUBLIC_TABS = [
  { to: '/inicio', label: 'Inicio', short: 'Inicio', icon: Home },
  { to: '/produccion', label: 'Publicaciones y proyectos', short: 'Publicaciones', icon: BookOpen },
  { to: '/docentes', label: 'Docentes', short: 'Docentes', icon: Users },
  { to: '/colaboraciones', label: 'Colaboraciones', short: 'Colaboraciones', icon: Network },
  { to: '/guia', label: 'Cómo leer los indicadores', short: 'Guía', icon: HelpCircle },
];

/** Solo el decano: comparar docentes. */
export const DEAN_TABS = [
  { to: '/comparar', label: 'Comparar docentes', short: 'Comparar', icon: GitCompareArrows },
];

/** El panel también está activo mientras se registra un producto (/products/new) o se importa de ORCID. */
const PROFESSOR_TABS = [
  {
    to: '/dashboard',
    label: 'Mi panel',
    short: 'Mi panel',
    icon: LayoutDashboard,
    also: ['/products/new', '/importar-orcid'],
  },
  { to: '/mis-envios', label: 'Mis envíos', short: 'Envíos', icon: FileStack },
  { to: '/notificaciones', label: 'Notificaciones', short: 'Avisos', icon: Bell },
];

/** El Revisor del consejo: la cola de revisión (HU12, CA35 y CA36). */
export const REVIEWER_TABS = [{ to: '/revision', label: 'Revisión', short: 'Revisión', icon: ClipboardCheck }];

export function tabsForRole(role) {
  if (role === 'dean') return [...PROFESSOR_TABS, ...PUBLIC_TABS, ...DEAN_TABS];
  if (role === 'reviewer') return [...REVIEWER_TABS, ...PUBLIC_TABS];
  return role === 'professor' ? [...PROFESSOR_TABS, ...PUBLIC_TABS] : PUBLIC_TABS;
}

export function isTabActive(tab, pathname) {
  return [tab.to, ...(tab.also ?? [])].some((path) => pathname === path || pathname.startsWith(`${path}/`));
}
