# Guion: presentación final de SIMAPCI-YT

Las slides están en `presentation_5min.tex` (8 slides, en inglés). Este guion va en español.

- **Slides:** 5 minutos en total, contados aparte.
- **Video de la demo:** `DEMO/SIMAPCI-demo.mp4`, a velocidad normal (x1). Dura **4:35** y no
  cuenta dentro de los 5 minutos.

## Reparto

| Persona | Rol | Slides | Tiempo de slides |
|---|---|---|---|
| **Persona 1** (nombre: ________) | Abre y explica el problema y la arquitectura | 1, 2, 3 | 0:00 – 2:00 |
| **Persona 2** (nombre: ________) | Explica la seguridad, la ingesta y los resultados; cierra | 4, 5, 7, 8 | 2:00 – 3:45 y 4:05 – 4:55 |
| **Persona 3** (nombre: ________) | Presenta la demo y narra el video | 6 + video | 3:45 – 4:05 (+ 4:35 de video) |

Orden en la exposición: slides 1 a 5 → slide 6 → **video (4:35)** → slides 7 y 8.

---

## Persona 1: slides 1 a 3 (≈ 2:00)

### Slide 1: Título (≈ 20 s)

> Buenos días. Somos Demian Viteri, Jhony Peñaherrera y Christopher Ortiz, y les presentamos
> SIMAPCI-YT: una aplicación web para gestionar la producción científica de la Escuela de
> Ciencias Matemáticas y Computacionales, la ECMC, con inicio de sesión mediante las cuentas
> institucionales por LDAP.

### Slide 2: Problem & Goal (≈ 50 s)

> Hoy la producción científica de la ECMC está dispersa: en hojas de cálculo personales, en
> perfiles como ORCID o Google Scholar y en los PDFs de los proyectos. No hay una sola fuente
> de verdad.
>
> Eso causa duplicados, porque nadie revisa de forma central si un DOI ya está registrado;
> metadatos con errores, porque todo se digita a mano; y reportes lentos para acreditación y
> financiamiento. Además, las cuentas del LDAP de la universidad no están conectadas a ningún
> registro.
>
> Nuestro objetivo fue un único registro, protegido con las cuentas institucionales, para
> cargar, validar, revisar y reportar la producción. Lo organizamos en 12 historias de usuario
> y cuatro perfiles: visitante, profesor, revisor y decano.

### Slide 3: Architecture & Delivery (≈ 50 s)

> Usamos una arquitectura de tres capas desacopladas. El cliente es una aplicación de una sola
> página en React 19 con Vite, con Recharts y d3 para los gráficos. La API es REST, en FastAPI
> con Python: SQLAlchemy maneja la base de datos, ldap3 y PyJWT la autenticación, y pdfplumber
> la lectura de PDFs. Y la capa de datos tiene MySQL 8, el LDAP institucional y tres servicios
> externos: Crossref, OpenAlex y ORCID.
>
> Trabajamos con Scrum en tres sprints, con las historias y los casos de prueba en Jira. Cada
> pull request pasa por integración continua: lint y pruebas del backend y del frontend, y el
> build. Si algo falla, el cambio no se integra a main.
>
> Ahora [Persona 2] les explica cómo funciona la autenticación.

---

## Persona 2: slides 4 y 5 (≈ 1:45)

### Slide 4: LDAP Authentication & Secure Sessions (≈ 65 s)

> El sistema no guarda contraseñas: el LDAP de la universidad es la única fuente de verdad.
>
> Cuando el usuario inicia sesión, la API hace dos pasos contra el LDAP. Primero, con una
> cuenta de servicio, busca al usuario en el directorio. Segundo, se autentica como ese usuario
> con la contraseña que ingresó, así que es el propio directorio el que la verifica. Luego
> revisa sus grupos para asignarle el rol de profesor o decano, y emite un token JWT firmado
> en una cookie. En el primer acceso se crea su perfil en la base.
>
> En seguridad seguimos OWASP ASVS. La cookie es HttpOnly, así que JavaScript no puede leer el
> token, y usa SameSite contra ataques CSRF. Al cerrar sesión, el token se revoca. Los errores
> de login son genéricos, para no revelar qué usuarios existen, y si el LDAP no responde en
> cinco segundos, la API devuelve un error en vez de quedarse colgada.

### Slide 5: Automated Metadata Ingestion (≈ 40 s)

> Para evitar la digitación manual, hay tres formas automáticas de cargar productos. Con un
> DOI, la API consulta Crossref, o OpenAlex si Crossref no lo tiene, y el formulario se llena
> solo. Desde ORCID se importan las obras públicas del profesor, sin duplicados. Y de un PDF de
> proyecto se extraen el título, los autores y el año.
>
> En todos los casos, el producto pasa por el control de duplicados y por la aprobación de un
> revisor antes de aparecer en el catálogo público.
>
> Ahora [Persona 3] les muestra todo esto funcionando.

---

## Persona 3: slide 6 y video (≈ 20 s de slide + 4:35 de video)

### Slide 6: Demo (≈ 20 s, antes de reproducir)

> Este video recorre el sistema de punta a punta, con los cuatro perfiles. Cada escena es una
> prueba automatizada de Playwright, que se ejecutó contra el backend real, la base MySQL y un
> servidor LDAP de prueba, sin simulaciones. Vamos a verlo.

### Narración sobre el video (velocidad x1)

El video no tiene audio, pero sí rótulos en pantalla. Sigan la imagen y dejen pausas: no hace
falta llenar cada segundo.

| Tiempo | Escena | Qué decir |
|---|---|---|
| 0:00 – 0:03 | Portada | — |
| 0:03 – 0:24 | Dashboard de la Escuela | "Empezamos sin iniciar sesión, como visitante. El dashboard muestra las métricas de producción de toda la Escuela: totales por tipo, por año y la evolución en el tiempo." |
| 0:24 – 0:48 | Catálogo público y filtros | "En el catálogo público se puede buscar y filtrar por tipo, año o línea de investigación. Los resultados están paginados y responden rápido incluso con más de mil productos." |
| 0:48 – 1:02 | Redes de colaboración | "Esta es la red de colaboración: cada nodo es un profesor y cada enlace, una publicación en coautoría." |
| 1:02 – 1:22 | Login LDAP del profesor | "Ahora un profesor inicia sesión por primera vez con su cuenta LDAP. No tiene cuenta previa en el sistema: su perfil se crea en este momento." |
| 1:22 – 1:52 | Registro por DOI | "Registra un artículo escribiendo solo el DOI. La API consulta Crossref y completa el título, los autores, la revista y el año." |
| 1:52 – 2:11 | Validación de duplicado | "Si intenta registrar el mismo DOI otra vez, el sistema lo detecta y lo avisa." |
| 2:11 – 2:33 | Proyecto desde PDF | "También puede subir el PDF de un proyecto. El sistema extrae los datos y muestra qué tan completa fue la extracción." |
| 2:33 – 3:07 | Revisión del revisor | "El producto queda pendiente. Un revisor lo aprueba; en el video se hace desde la documentación interactiva de la API, con Swagger." |
| 3:07 – 3:29 | Notificación al profesor | "Al aprobarse, el profesor recibe una notificación con el cambio de estado." |
| 3:29 – 3:41 | Producto en el catálogo | "Y el producto aprobado ya aparece en el catálogo público." |
| 3:41 – 4:05 | Vista del decano | "Ahora entra el decano. Su rol viene de un grupo del LDAP, y puede comparar la producción de los profesores." |
| 4:05 – 4:15 | Descarga filtrada | "Puede descargar la producción filtrada para sus reportes." |
| 4:15 – 4:30 | Pruebas automatizadas | "Por último, esta es la salida real de las pruebas del backend y del frontend, de la misma corrida que grabó el video." |
| 4:30 – 4:35 | Cierre | — |

Al terminar:

> Con esto cerramos la demo. [Persona 2] presenta los resultados.

---

## Persona 2: slides 7 y 8 (≈ 50 s)

### Slide 7: Verification & Conclusions (≈ 45 s)

> En cada push corren 818 pruebas automatizadas: 639 del backend y 179 del frontend. En ellas
> se simulan el LDAP y los servicios externos, incluso sus fallas.
>
> Nuestra meta de rendimiento era un percentil 95 menor a 500 milisegundos. El catálogo con 20
> usuarios concurrentes responde en unos 190 milisegundos, y el login en unos 6.
>
> En resumen, logramos una arquitectura desacoplada, autenticación institucional sin guardar
> contraseñas y carga automática de metadatos. Como limitación, el despliegue depende de que la
> universidad nos dé acceso al LDAP y a un servidor. Como trabajo futuro, queremos una prueba
> de carga con 50 usuarios y un estudio de usabilidad.

### Slide 8: Thank You (≈ 10 s)

> Muchas gracias por su atención. Quedamos atentos a sus preguntas.

---

## Consejos

- Ensayen las slides con cronómetro, **sin contar el video**: deben quedar en 5:00 o menos.
- Si van tarde, recorten primero los detalles de las librerías en la slide 3 y del PDF en la
  slide 5.
- Dejen el video abierto, en pantalla completa y en pausa en el primer cuadro antes de empezar.
- El cambio de persona se marca con la última frase de cada parte ("Ahora [Persona 2]…"); no
  hace falta presentarse de nuevo.
