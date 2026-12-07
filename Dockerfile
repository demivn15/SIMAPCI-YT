# API de SIMAPCI (FastAPI) para producción. Ver docs/despliegue.md.
#
#   docker build -t simapci-api .
#
# Al arrancar aplica las migraciones (alembic upgrade head) y levanta uvicorn detrás del proxy.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=America/Guayaquil

WORKDIR /app

# Versiones exactas (constraints.txt): cada despliegue instala lo mismo que se probó
COPY requirements.txt constraints.txt ./
RUN pip install -r requirements.txt -c constraints.txt

COPY alembic.ini .
COPY migrations ./migrations
COPY app ./app
COPY scripts ./scripts
COPY docker/entrypoint.sh /entrypoint.sh

# Sin privilegios de root dentro del contenedor
RUN chmod +x /entrypoint.sh && useradd --system --uid 10001 --no-create-home simapci
USER simapci

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"

ENTRYPOINT ["/entrypoint.sh"]
