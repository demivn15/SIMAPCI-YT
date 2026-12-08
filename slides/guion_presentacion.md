# Guion: presentación final de SIMAPCI-YT (5 minutos)

Las slides están en `presentation_5min.tex` (8 slides, en inglés). Este guion va en español.

## Reparto

| Persona | Rol | Slides | Tiempo |
|---|---|---|---|
| **Persona 1** (nombre: ________) | Abre y explica el problema y la arquitectura | 1, 2, 3 | 0:00 – 1:10 |
| **Persona 2** (nombre: ________) | Explica seguridad, ingesta y resultados; cierra | 4, 5, 7, 8 | 1:10 – 2:10 y 4:30 – 5:00 |
| **Persona 3** (nombre: ________) | Presenta el video de la demo | 6 + video | 2:10 – 4:30 |

## Ojo con el video

`DEMO/SIMAPCI-demo.mp4` dura **4:35**, casi los 5 minutos completos. Si el video cuenta dentro de
los 5 minutos, hay que pasarlo **a velocidad 2x** (queda en unos 2:15). Hay dos formas:

- En VLC o en el reproductor que usen: velocidad 2x.
- Exportar antes una versión 2x, que no depende del reproductor (el video no tiene audio):

  ```bash
  ffmpeg -i DEMO/SIMAPCI-demo.mp4 -filter:v "setpts=0.5*PTS" -an DEMO/SIMAPCI-demo-2x.mp4
  ```

Si el video **no** cuenta dentro de los 5 minutos, pásenlo a velocidad normal y la Persona 3 usa
la columna "Video original" de la tabla de su parte.

---

## Persona 1: slides 1 a 3 (≈ 1:10)

### Slide 1: Título (≈ 10 s)

> Buenos días. Somos Demian Viteri, Jhony Peñaherrera y Christopher Ortiz, y les presentamos
> SIMAPCI-YT: una aplicación web para gestionar la producción científica de la Escuela de
> Ciencias Matemáticas y Computacionales, con inicio de sesión institucional por LDAP.

### Slide 2: Problem & Goal (≈ 30 s)

> Hoy la producción científica de la ECMC está dispersa: en archivos personales, en perfiles
> como ORCID y en PDFs de proyectos. No hay una sola fuente de verdad. Eso causa registros
> duplicados, porque nadie revisa el DOI de forma central; metadatos con errores de digitación;
> y reportes lentos para acreditación y financiamiento.
>
> Nuestro objetivo fue un único registro, protegido con las cuentas institucionales, que
> permita cargar, validar, revisar y reportar la producción. Lo organizamos en 12 historias de
> usuario y cuatro perfiles: visitante, profesor, revisor y decano.

### Slide 3: Architecture & Delivery (≈ 30 s)

> La arquitectura tiene tres capas desacopladas. El cliente es una SPA en React 19 con Vite.
> La API es REST, hecha en FastAPI con SQLAlchemy. Y la capa de datos usa MySQL 8, el LDAP
> institucional y servicios externos: Crossref, OpenAlex y ORCID.
>
> Trabajamos con Scrum en tres sprints, con Jira. Cada pull request pasa por integración
> continua: lint y pruebas del backend y del frontend, y el build. Si algo falla, no se mezcla.
>
> Ahora mi compañero les explica cómo funciona la autenticación.

---

## Persona 2: slides 4 y 5 (≈ 1:00)

### Slide 4: LDAP Authentication & Secure Sessions (≈ 35 s)

> El sistema no guarda contraseñas. Cuando el usuario inicia sesión, la API hace dos pasos
> contra el LDAP: primero busca al usuario con una cuenta de servicio, y luego valida su
> contraseña directamente en el directorio. Después revisa sus grupos para asignarle el rol de
> profesor o decano, y emite un JWT firmado en una cookie HttpOnly. En el primer acceso se
> crea su perfil en la base.
>
> Para la seguridad seguimos OWASP ASVS: la cookie no es accesible desde JavaScript y usa
> SameSite para mitigar CSRF; al cerrar sesión, el token se revoca; y los errores de login
> son genéricos para no revelar qué usuarios existen.

### Slide 5: Automated Metadata Ingestion (≈ 25 s)

> Para evitar la digitación manual, hay tres formas de cargar productos. Con un DOI, se
> consulta Crossref y, si falla, OpenAlex, y el formulario se llena solo. Desde ORCID se
> importan las obras públicas del profesor, sin duplicados. Y de un PDF de proyecto se extraen
> título, autores y año. Todo producto pasa por el control de duplicados y por la aprobación de
> un revisor antes de aparecer en el catálogo público.
>
> Ahora [Persona 3] les muestra todo esto funcionando.

---

## Persona 3: slide 6 y video (≈ 2:20)

### Slide 6: Demo (≈ 5 s, antes de reproducir)

> Este video recorre el sistema de punta a punta. Cada escena es una prueba automatizada de
> Playwright, ejecutada contra el backend real y un servidor LDAP de prueba, sin simulaciones.

### Narración sobre el video (a 2x)

Hablen poco y sigan la imagen; el video ya trae rótulos en pantalla.

| Video 2x | Video original | Qué se ve | Qué decir |
|---|---|---|---|
| 0:00 – 0:24 | 0:00 – 0:48 | Dashboard y catálogo público | "Sin iniciar sesión, un visitante ve el dashboard de la Escuela y busca en el catálogo con filtros." |
| 0:24 – 0:31 | 0:48 – 1:02 | Redes de colaboración | "Aquí, la red de colaboración entre profesores." |
| 0:31 – 0:56 | 1:02 – 1:52 | Login LDAP y registro por DOI | "Un profesor entra por primera vez con su cuenta LDAP. Registra un artículo solo con el DOI, y los datos se completan desde Crossref." |
| 0:56 – 1:05 | 1:52 – 2:11 | Duplicado | "Si intenta registrar el mismo DOI, el sistema lo detecta como duplicado." |
| 1:05 – 1:16 | 2:11 – 2:33 | Proyecto desde PDF | "También puede subir un PDF de proyecto y los campos se extraen solos." |
| 1:16 – 1:44 | 2:33 – 3:29 | Revisor y notificación | "Un revisor aprueba el producto, y el profesor recibe una notificación." |
| 1:44 – 2:02 | 3:29 – 4:05 | Catálogo y vista del decano | "El producto ya aparece en el catálogo público. El decano puede comparar la producción de los profesores." |
| 2:02 – 2:17 | 4:05 – 4:35 | Descarga y pruebas | "Por último, la descarga filtrada y la corrida real de las pruebas automatizadas." |

Al terminar:

> Con esto cierro la demo. [Persona 2] presenta los resultados.

---

## Persona 2: slides 7 y 8 (≈ 30 s)

### Slide 7: Verification & Conclusions (≈ 25 s)

> En cada push corren 818 pruebas automatizadas: 639 del backend y 179 del frontend. En
> rendimiento, el catálogo con 20 usuarios responde con un percentil 95 de unos 190
> milisegundos, bajo la meta de 500.
>
> En resumen, logramos una arquitectura desacoplada, autenticación institucional sin guardar
> contraseñas y carga automática de metadatos. Como pendiente, el despliegue depende del acceso
> al LDAP y al servidor de la universidad, y queremos hacer una prueba de carga con 50 usuarios
> y un estudio de usabilidad.

### Slide 8: Thank You (≈ 5 s)

> Muchas gracias. Quedamos atentos a sus preguntas.

---

## Consejos para no pasarse

- Ensayen con cronómetro. Si van tarde al llegar a la demo, la Persona 3 puede saltarse la
  narración de las redes de colaboración y de la descarga.
- Dejen el video abierto y en pausa en el primer cuadro antes de empezar, para no perder tiempo
  buscándolo.
- El cambio de persona se marca con la última frase de cada parte ("Ahora mi compañero…"); no
  hace falta presentarse de nuevo.
