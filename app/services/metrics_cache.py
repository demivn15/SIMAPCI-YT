"""
File: metrics_cache.py
Description: Caché de las métricas del dashboard - T-HU09-04 (PGPCECMC-74), CA26, CA27 y CA29.

Las métricas se calculan en memoria sobre todas las obras verificadas (metrics_service). Cada
página del dashboard pide varias a la vez y casi siempre con los mismos filtros, así que se guarda
el resultado de cada cálculo y se reutiliza mientras los datos no cambien.

Cuándo se invalida (para no mostrar datos viejos, CA26 y CA29):
- Al instante, cuando este proceso guarda cambios en productos, indicadores o usuarios: un evento
  de SQLAlchemy (`after_flush`) sube un contador de versión que es parte de la clave.
- Si otro proceso cambió la BD (el script de carga, otro worker de uvicorn), lo detecta una huella
  barata de los datos (conteos y última modificación) que también es parte de la clave.

El caché es por proceso y de tamaño acotado (las claves más viejas salen primero). Se devuelve
siempre una copia, para que quien la reciba pueda modificarla sin tocar lo guardado. Si varias
peticiones piden a la vez el mismo cálculo (todos abren el inicio al mismo tiempo), solo una lo
hace y las demás esperan y reutilizan su resultado.
"""

from __future__ import annotations

import copy
import threading
from collections import OrderedDict
from collections.abc import Callable
from functools import wraps

from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.product_bibliometrics import ProductBibliometrics
from app.models.user import User

MAX_ENTRIES = 256
_WATCHED = (Product, ProductBibliometrics, User)

_lock = threading.Lock()
_entries: OrderedDict[tuple, object] = OrderedDict()
_key_locks: dict[tuple, threading.Lock] = {}
_version = 0
stats = {"hits": 0, "misses": 0}


def bump() -> None:
    """Marca que los datos cambiaron: las métricas guardadas dejan de servir."""
    global _version
    with _lock:
        _version += 1
        _entries.clear()
        _key_locks.clear()


def _cached_copy(key: tuple):
    """(True, copia del valor guardado) o (False, None) si no está. Se llama con el candado global."""
    if key in _entries:
        _entries.move_to_end(key)
        stats["hits"] += 1
        return True, copy.deepcopy(_entries[key])
    return False, None


def clear() -> None:
    """Vacía el caché (pruebas y mantenimiento)."""
    bump()


@event.listens_for(Session, "after_flush")
def _invalidate_on_write(session: Session, _flush_context) -> None:
    changed = (*session.new, *session.dirty, *session.deleted)
    if any(isinstance(obj, _WATCHED) for obj in changed):
        bump()


def _fingerprint(db: Session) -> tuple:
    """Huella de los datos que usan las métricas, para notar cambios hechos por otro proceso."""
    products = db.execute(select(func.count(Product.id), func.max(Product.updated_at))).one()
    metrics = db.execute(
        select(func.count(ProductBibliometrics.product_id), func.max(ProductBibliometrics.updated_at))
    ).one()
    users = db.execute(select(func.count(User.id), func.max(User.updated_at))).one()
    return (*products, *metrics, *users)


def cached(name: str) -> Callable:
    """Decorador para funciones `f(db, *args, **kwargs)` cuyos argumentos (sin db) son hashables."""

    def decorator(function: Callable) -> Callable:
        @wraps(function)
        def wrapper(db: Session, *args, **kwargs):
            key = (name, args, tuple(sorted(kwargs.items())), _version, _fingerprint(db))
            with _lock:
                found, value = _cached_copy(key)
                if found:
                    return value
                key_lock = _key_locks.setdefault(key, threading.Lock())
            # Un solo cálculo por clave: los demás esperan aquí y luego leen el resultado guardado.
            with key_lock:
                with _lock:
                    found, value = _cached_copy(key)
                if found:
                    return value
                value = function(db, *args, **kwargs)
                with _lock:
                    stats["misses"] += 1
                    # Si los datos cambiaron mientras se calculaba, no se guarda un resultado viejo.
                    if key[3] == _version:
                        _entries[key] = copy.deepcopy(value)
                        while len(_entries) > MAX_ENTRIES:
                            _entries.popitem(last=False)
                    _key_locks.pop(key, None)
            return value

        wrapper.uncached = function
        return wrapper

    return decorator
