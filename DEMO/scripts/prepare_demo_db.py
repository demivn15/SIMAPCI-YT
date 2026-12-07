"""
Deja la base en un estado conocido antes de grabar la demo, sin tocar los datos de la ECMC.

1. Comprueba que está cargada la base de demo (50 profesores y al menos 1015 productos verificados).
2. Borra solo lo que crean las escenas:
   - la cuenta del profesor de la demo (`hermes`), con sus productos y notificaciones, para que
     la escena 4 muestre un primer acceso real;
   - cualquier producto con el DOI de la demo, sea de quien sea.
3. Asigna el rol de Revisor a `professor` (asignar_revisor.py).

Uso (desde la raíz del repositorio):
    python DEMO/scripts/prepare_demo_db.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import delete, func, select  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models.notification import Notification  # noqa: E402
from app.models.product import Product  # noqa: E402
from app.models.product_bibliometrics import ProductBibliometrics  # noqa: E402
from app.models.user import User  # noqa: E402
from asignar_revisor import assign_reviewer  # noqa: E402

# Deben coincidir con DEMO/e2e/support/demo-data.ts
DEMO_PROFESSOR_USERNAME = "hermes"
DEMO_DOI = "10.1038/nature14539"
EXPECTED_SEED_PRODUCTS = 1015


def _delete_products(db, product_ids: list[str]) -> int:
    if not product_ids:
        return 0
    db.execute(delete(Notification).where(Notification.product_id.in_(product_ids)))
    db.execute(delete(ProductBibliometrics).where(ProductBibliometrics.product_id.in_(product_ids)))
    return db.execute(delete(Product).where(Product.id.in_(product_ids))).rowcount


def check_seed(db) -> None:
    verified = db.scalar(select(func.count()).select_from(Product).where(Product.status == "verificado"))
    if verified < EXPECTED_SEED_PRODUCTS:
        raise SystemExit(
            f"Solo hay {verified} productos verificados: carga la base de demo primero "
            "(python -m scripts.demo.seed_ecmc_orcid y python -m scripts.demo.completar_openalex)."
        )
    print(f"base de demo: {verified} productos verificados")


def reset_demo_state(db) -> None:
    removed = _delete_products(db, list(db.scalars(select(Product.id).where(func.lower(Product.doi) == DEMO_DOI))))
    print(f"productos con el DOI de la demo borrados: {removed}")

    professor = db.scalar(select(User).where(User.username == DEMO_PROFESSOR_USERNAME))
    if professor is not None:
        owned = list(db.scalars(select(Product.id).where(Product.owner_id == professor.id)))
        print(f"productos de {DEMO_PROFESSOR_USERNAME} borrados: {_delete_products(db, owned)}")
        db.execute(delete(Notification).where(Notification.user_id == professor.id))
        db.delete(professor)
        print(f"cuenta {DEMO_PROFESSOR_USERNAME} borrada (la escena 4 la vuelve a crear en el primer acceso)")
    db.commit()


def main() -> int:
    with SessionLocal() as db:
        check_seed(db)
        reset_demo_state(db)
        print(assign_reviewer(db))
    return 0


if __name__ == "__main__":
    sys.exit(main())
