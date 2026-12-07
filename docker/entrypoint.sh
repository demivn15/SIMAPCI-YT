#!/bin/sh
# Arranque de la API en producción (Dockerfile). Ver docs/despliegue.md.
#  1. Espera a que la base de datos responda (MySQL puede tardar en arrancar).
#  2. Aplica las migraciones pendientes (alembic upgrade head), salvo RUN_MIGRATIONS=false.
#  3. Levanta uvicorn confiando en las cabeceras X-Forwarded-* del proxy (nginx).
set -eu

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "Esperando la base de datos..."
  python - <<'PY'
import sys
import time

from sqlalchemy import create_engine, text

from app.core.config import settings

engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
for intento in range(30):
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        break
    except Exception as exc:  # noqa: BLE001
        print(f"  la base de datos todavía no responde ({type(exc).__name__}); reintento {intento + 1}/30")
        time.sleep(2)
else:
    sys.exit("La base de datos no respondió en 60 s. Revise DATABASE_URL y que MySQL esté encendido.")
PY
  echo "Aplicando migraciones..."
  alembic upgrade head
fi

exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --proxy-headers \
  --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-*}"
