"""
Genera DEMO/assets/proyecto-demo.pdf: la portada de proyecto que usan las pruebas de HU04
(tests/support/portadas_proyecto.py), sin datos personales reales.

Uso (desde la raíz del repositorio):
    python DEMO/scripts/generar_pdf_proyecto.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tests.support.portadas_proyecto import PORTADA_PROYECTO, pdf_de_paginas  # noqa: E402

OUTPUT = ROOT / "DEMO" / "assets" / "proyecto-demo.pdf"


def main() -> int:
    OUTPUT.write_bytes(pdf_de_paginas([PORTADA_PROYECTO]))
    print(f"PDF de demo: {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
