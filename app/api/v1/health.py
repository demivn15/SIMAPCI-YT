"""
File: health.py
Description: Estado del servicio para el despliegue (monitoreo, healthcheck del contenedor y del
proxy). GET / (main.py) solo dice que la API arrancó; GET /api/v1/health además comprueba que la
base de datos responde, que es lo que falla primero en un servidor nuevo (credenciales, red o
MySQL apagado).

No expone detalles internos: ni la URL de la base ni el error, que quedan en el log del servidor.
"""

import logging

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health")
def health(response: Response, db: Session = Depends(get_db)) -> dict:
    """200 si la API y la base de datos responden; 503 si la base no responde."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("La base de datos no responde")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "error", "database": "unavailable"}
    return {"status": "ok", "database": "ok"}
