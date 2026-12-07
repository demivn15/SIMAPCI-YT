# Frontend de SIMAPCI para producción: compila la SPA con Vite y la sirve con nginx, que además
# pasa /api/ a la API. Así página y API quedan en el mismo dominio (la cookie de sesión funciona
# sin CORS). Ver docs/despliegue.md.
#
#   docker build -t simapci-web frontend
FROM node:22-alpine AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Ruta relativa: el navegador llama a la API en el mismo dominio (/api/v1), a través de nginx.
ARG VITE_API_URL=/api/v1
ENV VITE_API_URL=${VITE_API_URL}
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
