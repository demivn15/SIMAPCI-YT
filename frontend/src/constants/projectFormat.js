/**
 * Formulario oficial de registro de inicio de proyectos de la Dirección de Investigación
 * (pedido del cliente, migración 0010). Los textos son los de las listas desplegables de la
 * plantilla y coinciden con app/models/project_format.py.
 */

// Grupos de investigación UITEY
export const RESEARCH_GROUPS = [
  'Análisis Numérico y Ciencias de los Datos',
  'CAtalysis Theory Spectroscopy',
  'Grupo de Investigación Aplicada En Materiales y Procesos',
  'Grupo Interdisciplinario de Sistemas Complejos',
  'Cosmología Inflacionaria',
  'Deep Learning, Autonomous Driving, Robotics and Computer Vision',
  'Geología y Geofísica Aplicada',
  'Data Science and Analytics – DataScienceYT',
  'Clima y Procesos de Superficie: Ciencia y Aplicaciones (HYDROCLIMA)',
  'Grupo de Astrofísica y Cosmología',
  'Phage Therapy Group',
  'Grupo de Investigación en Análisis Matemático y Ecuaciones Diferenciales Parciales -GANEDP',
  'Grupo de Investigación en Energía y Sostenibilidad',
  'Advanced fuNcTiOnal Nanomaterials (ANTON)',
  'Grupo de Investigación en Química Médica',
  'Nanostructured Materials Engineering Group',
  'Communication Networks and Intelligent Services Research Group',
  'Investigación en Cadenas Agroproductivas',
  'Grupo de Investigación en Aplicaciones Avanzadas de Nano Tecnología',
  'Grupo de Investigación Interdisciplinaria en Matemáticas',
];

// Campo detallado según la Clasificación Internacional Normalizada de la Educación (CINE)
export const CINE_FIELDS = [
  'Ciencias de la Educación',
  'Formación para docentes de educación preprimaria',
  'Formación para docentes sin asignaturas de especialización',
  'Formación para docentes con asignaturas de especialización',
  'Técnicas audiovisuales y producción para medios de comunicación',
  'Diseño',
  'Artes',
  'Música y artes escénicas',
  'Artes literarias',
  'Religión, teología y saberes ancestrales',
  'Historia y arqueología',
  'Filosofía',
  'Idiomas',
  'Literatura y lingüística',
  'Economía',
  'Ciencias políticas',
  'Psicología',
  'Estudios sociales y culturales',
  'Estudios de género',
  'Geografía y territorio',
  'Estudios socioambientales',
  'Desarrollo territorial rural',
  'Economía matemática',
  'Psicoanálisis',
  'Estudios internacionales',
  'Estudios andinos',
  'Periodismo y comunicación',
  'Bibliotecología, documentación y archivología',
  'Contabilidad y auditoría',
  'Gestión financiera',
  'Administración',
  'Marketing y publicidad',
  'Información gerencial',
  'Comercio',
  'Competencias laborales',
  'Negocios internacionales',
  'Gestión de la ciencia y la tecnología',
  'Contabilidad y Finanzas',
  'Derecho',
  'Derechos humanos',
  'Biología',
  'Bioquímica',
  'Biofísica',
  'Biofarmacéutica',
  'Biomedicina',
  'Genética',
  'Biodiversidad',
  'Neurociencias',
  'Ciencia y tecnología de los alimentos',
  'Biociencias',
  'Ciencias del medio ambiente',
  'Recursos naturales renovables',
  'Química',
  'Ciencias de la tierra',
  'Física',
  'Ciencias marítimas',
  'Ciencias marinas',
  'Matemáticas',
  'Estadística',
  'Logística y transporte',
  'Ciencias computacionales',
  'Diseño y administración de redes y bases de datos',
  'Desarrollo y análisis de software y aplicaciones',
  'Sistemas de información',
  'Auditoría de tecnologías',
  'Química aplicada',
  'Tecnologías de protección del medio ambiente',
  'Electricidad y energía',
  'Electrónica, automatización y sonido',
  'Mecánica y profesiones afines a la metalistería',
  'Diseño y construcción de vehículos, barcos y aeronaves motorizados',
  'Tecnologías nucleares y energéticas',
  'Mecatrónica',
  'Hidráulica',
  'Telecomunicaciones',
  'Nanotecnología',
  'Procesamiento de alimentos',
  'Materiales',
  'Productos textiles',
  'Minería y extracción',
  'Producción industrial',
  'Seguridad industrial',
  'Diseño industrial y de procesos',
  'Mantenimiento industrial',
  'Bioingeniería',
  'Urbanismo y restauración',
  'Construcción e ingeniería civil',
  'Arquitectura',
  'Producción agrícola y ganadera',
  'Silvicultura',
  'Pesca',
  'Veterinaria',
  'Odontología',
  'Medicina',
  'Enfermería y obstetricia',
  'Tecnología de diagnóstico y tratamiento médico',
  'Terapia, rehabilitación, tratamiento de la salud y salud mental',
  'Farmacia',
  'Terapias alternativas y complementarias',
  'Salud pública',
  'Asistencia a adultos mayores y discapacitados',
  'Asistencia a la infancia y servicios para jóvenes',
  'Hotelería y gastronomía',
  'Actividad física',
  'Turismo y hotelería',
  'Prevención y gestión de riesgos',
  'Seguridad y salud ocupacional',
  'Educación policial, militar y defensa',
  'Seguridad ciudadana',
  'Gestión del transporte',
];

// Rol de cada integrante del proyecto (incluido el director)
export const PROJECT_MEMBER_ROLES = [
  'Director',
  'Codirector',
  'Personal académico',
  'Personal académico de apoyo',
  'Estudiante de pregrado',
  'Estudiante de maestría',
  'Estudiante de doctorado',
  'Personal administrativo',
  'Colaborador externo',
];

// Tiempo total de ejecución y resumen (mismos límites que la API)
export const MIN_PROJECT_MONTHS = 6;
export const MAX_PROJECT_MONTHS = 24;
export const MAX_PROJECT_ABSTRACT_WORDS = 200;

const DAYS_PER_MONTH = 30.4375;
const DAY_MS = 24 * 60 * 60 * 1000;

/** Meses entre dos fechas «AAAA-MM-DD» (misma cuenta que la API); null si falta alguna. */
export function durationMonths(startDate, endDate) {
  if (!startDate || !endDate) return null;
  const days = (Date.parse(`${endDate}T00:00:00Z`) - Date.parse(`${startDate}T00:00:00Z`)) / DAY_MS;
  if (Number.isNaN(days)) return null;
  return Math.round(days / DAYS_PER_MONTH);
}

/** Palabras de un texto (para el límite del resumen del proyecto). */
export function countWords(text) {
  return (text || '').trim().split(/\s+/).filter(Boolean).length;
}
