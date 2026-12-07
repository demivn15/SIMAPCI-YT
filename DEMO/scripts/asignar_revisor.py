"""
Asigna el rol de Revisor («reviewer») a una cuenta del LDAP de prueba. Idempotente.

El rol de Revisor no viene de LDAP: `UserService._directory_role` lo conserva si ya está en la
base, pero el repositorio no trae ningún mecanismo para asignarlo (solo SQL manual). Este script
lo hace para la demo. La cuenta debe pasar el control de grupos del login (admin_staff o el grupo
del decano), así que se usa `professor` (Hubert J. Farnsworth, grupo admin_staff).

Si la cuenta todavía no existe (nunca inició sesión), se crea con los datos del LDAP de prueba,
igual que la crearía el primer login; en el siguiente login se sincroniza con el directorio.

Uso (desde la raíz del repositorio):
    python DEMO/scripts/asignar_revisor.py [usuario]
"""

import sys
from pathlib import Path

# Raíz del repositorio en el path para importar `app`
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sqlalchemy import select  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models.user import ROLE_REVIEWER, User  # noqa: E402

REVIEWER_USERNAME = "professor"

# Datos públicos del LDAP de prueba (rroemhild/test-openldap), solo para crear la cuenta si falta.
TEST_LDAP_IDENTITIES = {
    "professor": ("Hubert J. Farnsworth", "professor@planetexpress.com"),
    "hermes": ("Hermes Conrad", "hermes@planetexpress.com"),
}


def assign_reviewer(db, username: str = REVIEWER_USERNAME) -> str:
    """Deja la cuenta con rol reviewer y activa. Devuelve qué hizo."""
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        if username not in TEST_LDAP_IDENTITIES:
            raise SystemExit(f"La cuenta {username!r} no existe: inicia sesión una vez con ella primero.")
        full_name, email = TEST_LDAP_IDENTITIES[username]
        db.add(User(username=username, full_name=full_name, email=email, role=ROLE_REVIEWER, is_active=True))
        db.commit()
        return f"{username}: creada con rol reviewer"
    if user.role == ROLE_REVIEWER and user.is_active:
        return f"{username}: ya tenía rol reviewer"
    user.role = ROLE_REVIEWER
    user.is_active = True
    db.commit()
    return f"{username}: rol cambiado a reviewer"


def main() -> int:
    username = sys.argv[1] if len(sys.argv) > 1 else REVIEWER_USERNAME
    with SessionLocal() as db:
        print(assign_reviewer(db, username))
    return 0


if __name__ == "__main__":
    sys.exit(main())
