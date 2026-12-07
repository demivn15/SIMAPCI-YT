/**
 * Catálogos del formulario de productos - T-HU03-01 (PGPCECMC-32).
 * Valores tomados del modelo de dominio del prototipo (src/types/index.ts y
 * src/constants/schools.ts). Los "value" son los que se envían a la API.
 *
 * Cambios pedidos por el cliente (migración 0008): «Obra de relevancia» en lugar de
 * «Publicación», línea de investigación «Otra», tipo de investigación, tipo de afiliación y
 * formato de proyecto. Los valores coinciden con app/models/product.py.
 */

export const PRODUCT_TYPES = [
  { value: 'publicacion', label: 'Obra de relevancia' },
  { value: 'proyecto', label: 'Proyecto de investigación' },
];

// Líneas de investigación oficiales de la ECMC
export const RESEARCH_LINES = [
  'Ecuaciones diferenciales, análisis matemático, modelamiento y optimización',
  'Ciencia de datos',
  'Computación científica',
  'Inteligencia artificial',
  'Tecnologías de la información',
  'Ciencia, Tecnología y Sociedad',
];

// «Otra»: la investigación se hizo con otra área y el profesor escribe la línea. En el catálogo,
// el filtro «Otras líneas» usa el mismo valor.
export const OTHER_RESEARCH_LINE = 'Otra';

export const PROJECT_STATUSES = [
  { value: 'activo', label: 'Activo' },
  { value: 'en_pausa', label: 'En pausa' },
  { value: 'finalizado', label: 'Finalizado' },
  { value: 'cancelado', label: 'Cancelado' },
];

// Subtipo de una obra de relevancia
export const WORK_TYPES = [
  { value: 'articulo', label: 'Artículo' },
  { value: 'articulo_revision', label: 'Artículo de revisión' },
  { value: 'capitulo_libro', label: 'Capítulo de libro' },
  { value: 'proceedings', label: 'Proceedings (memorias de congreso)' },
  { value: 'libro', label: 'Libro' },
  { value: 'editorial', label: 'Editorial' },
];

// Lista oficial del formulario de proyectos de la Dirección de Investigación (migración 0010)
export const RESEARCH_TYPES = [
  { value: 'aplicada', label: 'Aplicada' },
  { value: 'basica', label: 'Básica' },
  { value: 'desarrollo_experimental', label: 'Desarrollo experimental' },
  { value: 'innovacion_tecnologica', label: 'Innovación tecnológica' },
  { value: 'formativa', label: 'Formativa' },
];

export const AFFILIATION_TYPES = [
  { value: 'solo_yachay', label: 'Solo Yachay Tech' },
  { value: 'yachay_y_otra', label: 'Yachay Tech y otra institución' },
  { value: 'otra_institucion', label: 'Otra institución' },
  { value: 'no_verificable', label: 'No verificable' },
];

export const FUNDING_TYPES = [
  { value: 'interno', label: 'Interno (Yachay Tech)' },
  { value: 'externo', label: 'Externo' },
  { value: 'cooperacion', label: 'Cooperación interinstitucional' },
  { value: 'sin_financiamiento', label: 'Sin financiamiento' },
];

export const SJR_QUARTILES = ['Q1', 'Q2', 'Q3', 'Q4'];

/** Etiqueta en español de un valor de catálogo; si no se conoce, el valor tal cual. */
export function optionLabel(options, value) {
  return options.find((option) => option.value === value)?.label ?? value;
}
