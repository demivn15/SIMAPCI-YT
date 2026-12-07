"""
File: main.py
Author: Demian Viteri
Description: FastAPI application entry point.
"""

from app.api.v1.auth import router as auth_router
from app.api.v1.health import router as health_router
from app.api.v1.integrations import router as integrations_router
from app.api.v1.metrics import router as metrics_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.products import router as products_router
from app.api.v1.professor import router as professor_router
from app.api.v1.registration import router as registration_router
from app.core.config import settings
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Scientific Production Management System")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,  # e.g., ["http://localhost:5173"]
    allow_credentials=True,                        # MANDATORY for cookies to travel cross-port
    allow_methods=["*"],                           # Allows all methods (GET, POST, OPTIONS, etc.)
    allow_headers=["*"],                           # Allows all headers (Content-Type, Authorization, etc.)
    expose_headers=["Content-Disposition"],        # HU11: el navegador puede leer el nombre del archivo descargado
)

# Include authentication routes
app.include_router(auth_router, prefix="/api/v1")
app.include_router(integrations_router, prefix="/api/v1")
app.include_router(products_router, prefix="/api/v1")
app.include_router(notifications_router, prefix="/api/v1")
app.include_router(professor_router, prefix="/api/v1")
app.include_router(registration_router, prefix="/api/v1")
app.include_router(metrics_router, prefix="/api/v1")
# Despliegue: estado de la API y de la base de datos (healthcheck del contenedor y monitoreo)
app.include_router(health_router, prefix="/api/v1")

@app.get("/")
def health_check():
    return {"status": "healthy", "service": "LDAP Auth API Running"}
