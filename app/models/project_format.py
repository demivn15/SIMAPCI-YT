"""
File: project_format.py
Description: Listas del formulario oficial de registro de inicio de proyectos de la Dirección de
Investigación (pedido del cliente). Los textos son los de las listas desplegables de la plantilla
«FORMULARIO Registro inicio proyectos», así que se guardan tal cual y se validan en la API.
"""

from datetime import date

# Grupos de investigación UITEY. Sin grupo, el campo queda vacío.
RESEARCH_GROUPS = (
    "Análisis Numérico y Ciencias de los Datos",
    "CAtalysis Theory Spectroscopy",
    "Grupo de Investigación Aplicada En Materiales y Procesos",
    "Grupo Interdisciplinario de Sistemas Complejos",
    "Cosmología Inflacionaria",
    "Deep Learning, Autonomous Driving, Robotics and Computer Vision",
    "Geología y Geofísica Aplicada",
    "Data Science and Analytics – DataScienceYT",
    "Clima y Procesos de Superficie: Ciencia y Aplicaciones (HYDROCLIMA)",
    "Grupo de Astrofísica y Cosmología",
    "Phage Therapy Group",
    "Grupo de Investigación en Análisis Matemático y Ecuaciones Diferenciales Parciales -GANEDP",
    "Grupo de Investigación en Energía y Sostenibilidad",
    "Advanced fuNcTiOnal Nanomaterials (ANTON)",
    "Grupo de Investigación en Química Médica",
    "Nanostructured Materials Engineering Group",
    "Communication Networks and Intelligent Services Research Group",
    "Investigación en Cadenas Agroproductivas",
    "Grupo de Investigación en Aplicaciones Avanzadas de Nano Tecnología",
    "Grupo de Investigación Interdisciplinaria en Matemáticas",
)

# Campo detallado según la Clasificación Internacional Normalizada de la Educación (CINE).
CINE_FIELDS = (
    "Ciencias de la Educación",
    "Formación para docentes de educación preprimaria",
    "Formación para docentes sin asignaturas de especialización",
    "Formación para docentes con asignaturas de especialización",
    "Técnicas audiovisuales y producción para medios de comunicación",
    "Diseño",
    "Artes",
    "Música y artes escénicas",
    "Artes literarias",
    "Religión, teología y saberes ancestrales",
    "Historia y arqueología",
    "Filosofía",
    "Idiomas",
    "Literatura y lingüística",
    "Economía",
    "Ciencias políticas",
    "Psicología",
    "Estudios sociales y culturales",
    "Estudios de género",
    "Geografía y territorio",
    "Estudios socioambientales",
    "Desarrollo territorial rural",
    "Economía matemática",
    "Psicoanálisis",
    "Estudios internacionales",
    "Estudios andinos",
    "Periodismo y comunicación",
    "Bibliotecología, documentación y archivología",
    "Contabilidad y auditoría",
    "Gestión financiera",
    "Administración",
    "Marketing y publicidad",
    "Información gerencial",
    "Comercio",
    "Competencias laborales",
    "Negocios internacionales",
    "Gestión de la ciencia y la tecnología",
    "Contabilidad y Finanzas",
    "Derecho",
    "Derechos humanos",
    "Biología",
    "Bioquímica",
    "Biofísica",
    "Biofarmacéutica",
    "Biomedicina",
    "Genética",
    "Biodiversidad",
    "Neurociencias",
    "Ciencia y tecnología de los alimentos",
    "Biociencias",
    "Ciencias del medio ambiente",
    "Recursos naturales renovables",
    "Química",
    "Ciencias de la tierra",
    "Física",
    "Ciencias marítimas",
    "Ciencias marinas",
    "Matemáticas",
    "Estadística",
    "Logística y transporte",
    "Ciencias computacionales",
    "Diseño y administración de redes y bases de datos",
    "Desarrollo y análisis de software y aplicaciones",
    "Sistemas de información",
    "Auditoría de tecnologías",
    "Química aplicada",
    "Tecnologías de protección del medio ambiente",
    "Electricidad y energía",
    "Electrónica, automatización y sonido",
    "Mecánica y profesiones afines a la metalistería",
    "Diseño y construcción de vehículos, barcos y aeronaves motorizados",
    "Tecnologías nucleares y energéticas",
    "Mecatrónica",
    "Hidráulica",
    "Telecomunicaciones",
    "Nanotecnología",
    "Procesamiento de alimentos",
    "Materiales",
    "Productos textiles",
    "Minería y extracción",
    "Producción industrial",
    "Seguridad industrial",
    "Diseño industrial y de procesos",
    "Mantenimiento industrial",
    "Bioingeniería",
    "Urbanismo y restauración",
    "Construcción e ingeniería civil",
    "Arquitectura",
    "Producción agrícola y ganadera",
    "Silvicultura",
    "Pesca",
    "Veterinaria",
    "Odontología",
    "Medicina",
    "Enfermería y obstetricia",
    "Tecnología de diagnóstico y tratamiento médico",
    "Terapia, rehabilitación, tratamiento de la salud y salud mental",
    "Farmacia",
    "Terapias alternativas y complementarias",
    "Salud pública",
    "Asistencia a adultos mayores y discapacitados",
    "Asistencia a la infancia y servicios para jóvenes",
    "Hotelería y gastronomía",
    "Actividad física",
    "Turismo y hotelería",
    "Prevención y gestión de riesgos",
    "Seguridad y salud ocupacional",
    "Educación policial, militar y defensa",
    "Seguridad ciudadana",
    "Gestión del transporte",
)

# Rol de cada integrante del proyecto (incluido el director).
PROJECT_MEMBER_ROLES = (
    "Director",
    "Codirector",
    "Personal académico",
    "Personal académico de apoyo",
    "Estudiante de pregrado",
    "Estudiante de maestría",
    "Estudiante de doctorado",
    "Personal administrativo",
    "Colaborador externo",
)

# Tiempo total de ejecución del proyecto, en meses.
MIN_PROJECT_MONTHS = 6
MAX_PROJECT_MONTHS = 24
# Palabras del resumen del proyecto.
MAX_PROJECT_ABSTRACT_WORDS = 200
# Integrantes que se pueden registrar en un proyecto.
MAX_PROJECT_MEMBERS = 50

# Días de un mes promedio (365,25 / 12): la duración se redondea al mes más cercano, así un
# proyecto del 1 de enero de 2026 al 31 de diciembre de 2027 dura 24 meses.
_DAYS_PER_MONTH = 30.4375


def duration_months(start: date, end: date) -> int:
    """Meses entre la fecha de inicio y la de fin (misma cuenta que el formulario web)."""
    return round((end - start).days / _DAYS_PER_MONTH)
