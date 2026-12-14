"""
File: deps.py
Author: Demian Viteri
Description: Hold security guards. Protect endpoints.
"""

from app.core.security import decode_access_token
from app.db.session import SessionLocal  # Adjust if your session factory is named differently
from fastapi import HTTPException, status, Depends
from fastapi.security import APIKeyCookie
from sqlalchemy.orm import Session
from typing import Generator

# Tells FastAPI to automatically extract the "access_token" cookie from requests
cookie_scheme = APIKeyCookie(name = "access_token", auto_error = False)

def get_current_user(token: str | None = Depends(cookie_scheme)) -> dict:
    """
    Dependency that validates the session JWT from the secure cookie.
    Ensures the user is authenticated (401 otherwise); does not check the role.
    """

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated. Missing session cookie."
        )

    # Decode and verify the JWT signature and expiration
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token. Please log in again."
        )

    # Return user details payload to be injected into the route function
    return {
        "user_id": payload.get("user_id"),
        "username": payload.get("sub"),
        "name": payload.get("name"),
        "email": payload.get("email"),
        "role": payload.get("role")
    }

def require_roles(*allowed_roles: str):
    """
    Dependency factory enforcing Role-Based Access Control (RBAC).
    Usage: Depends(require_roles("professor")). Anonymous callers get 401, authenticated
    users without one of the allowed roles get 403.
    """

    def role_guard(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. Insufficient privileges."
            )
        return current_user

    return role_guard

# Guard for professor-only (private) functions. El decano también es profesor: puede registrar
# obras, ver sus notificaciones y renovar su sesión.
get_current_professor = require_roles("professor", "dean")

# Guard for the dean's functions («Comparar docentes»)
get_current_dean = require_roles("dean")

# Guard for the council's review functions (review queue and decisions).
# Corrects defect D-05: these routes used get_current_professor, so a council member signing in
# with role 'reviewer' in their token got 403 and nobody could review through the API, which also
# meant the verification and rejection notifications of HU08 never fired (T-HU08-05, PGPCECMC-93).
get_current_reviewer = require_roles("reviewer")

# D-24: the session itself (/auth/me and /auth/refresh) belongs to every role of the system. With
# the professor guard there, a council member got 403 and the frontend treated them as a visitor.
get_current_member = require_roles("professor", "dean", "reviewer")

def get_db() -> Generator[Session, None, None]:
    """
    Dependency that creates a new SQLAlchemy database session for each request
    and closes it when the request is finished.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
