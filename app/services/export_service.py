"""
File: export_service.py
Description: Descarga de la información filtrada - HU11 (T-HU11-02 a T-HU11-06). CA31, CA32, CA33.

El contenido sale de la MISMA consulta que el catálogo filtrado de HU06 (catalog_service), así que el
archivo trae exactamente los productos y campos de la vista que el usuario tiene en pantalla (CA32).
Se genera en tres formatos (CA31):
- CSV en UTF-8 con BOM, para que Excel muestre bien las tildes.
- Excel (.xlsx) con openpyxl: hoja «Producción» con encabezado fijo y filtros, y hoja «Filtros».
- PDF con fpdf2, con la plantilla del historial: encabezado institucional, filtros aplicados, fecha,
  obras agrupadas por año y número de página. Usa DejaVu Sans (app/assets/fonts) para que salgan
  tildes, eñes y otros caracteres de los títulos.

CA33 (resultados vacíos, errores y volumen): este módulo solo genera; el endpoint responde 404 si no
hay resultados, 413 si superan MAX_EXPORT_ROWS y un mensaje claro si la generación falla, sin
entregar nunca un archivo vacío o a medias.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from itertools import groupby
from pathlib import Path

from app.models.product import Product

MAX_EXPORT_ROWS = 5000
FONTS_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
INSTITUTION = "Escuela de Ciencias Matemáticas y Computacionales · Universidad Yachay Tech"
FORMATS = {
    "csv": ("text/csv; charset=utf-8", "csv"),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
    "pdf": ("application/pdf", "pdf"),
}

TYPE_LABELS = {"publicacion": "Obra de relevancia", "proyecto": "Proyecto de investigación"}
WORK_TYPE_LABELS = {
    "articulo": "Artículo", "articulo_revision": "Artículo de revisión", "capitulo_libro": "Capítulo de libro",
    "proceedings": "Proceedings (memorias de congreso)", "libro": "Libro", "editorial": "Editorial",
}
# Lista oficial del formulario de proyectos de la Dirección de Investigación (migración 0010)
RESEARCH_TYPE_LABELS = {
    "aplicada": "Aplicada", "basica": "Básica", "desarrollo_experimental": "Desarrollo experimental",
    "innovacion_tecnologica": "Innovación tecnológica", "formativa": "Formativa",
}
AFFILIATION_LABELS = {
    "solo_yachay": "Solo Yachay Tech", "yachay_y_otra": "Yachay Tech y otra institución",
    "otra_institucion": "Otra institución", "no_verificable": "No verificable",
}
PROJECT_STATUS_LABELS = {"activo": "Activo", "en_pausa": "En pausa", "finalizado": "Finalizado", "cancelado": "Cancelado"}
FUNDING_LABELS = {
    "interno": "Interno (Yachay Tech)", "externo": "Externo", "cooperacion": "Cooperación interinstitucional",
    "sin_financiamiento": "Sin financiamiento",
}
SOURCE_LABELS = {"manual": "Registro del profesor", "orcid": "Importado (ORCID / base consolidada)"}


def _label(labels: dict[str, str], value: str | None) -> str:
    return labels.get(value, value) if value else ""


def _yes_no(flag: bool | None, detail: str | None) -> str:
    """Red o enfoque intercultural del proyecto: «Sí: <detalle>», «No» o vacío."""
    if flag is True:
        return f"Sí: {detail}" if detail else "Sí"
    return "No" if flag is False else ""


def _members(product: Product) -> str:
    """Integrantes del proyecto: «Nombre (rol, institución)», separados por punto y coma."""
    people = []
    for member in product.members or []:
        extra = ", ".join(x for x in (member.get("role"), member.get("institution")) if x)
        people.append(f"{member.get('name')} ({extra})" if extra else str(member.get("name")))
    return "; ".join(people)


# Columnas del archivo: encabezado y cómo se obtiene el valor de cada producto (CA32).
COLUMNS: list[tuple[str, Callable[[Product], object]]] = [
    ("Título", lambda p: p.title),
    ("Tipo de producto", lambda p: _label(TYPE_LABELS, p.type)),
    ("Tipo de obra", lambda p: _label(WORK_TYPE_LABELS, p.work_type)),
    ("Autores", lambda p: "; ".join(p.authors or [])),
    ("Año", lambda p: p.year),
    ("Línea de investigación", lambda p: p.research_line),
    ("Tipo de investigación", lambda p: _label(RESEARCH_TYPE_LABELS, p.research_type)),
    ("Tipo de afiliación", lambda p: _label(AFFILIATION_LABELS, p.affiliation_type)),
    ("Revista o medio", lambda p: p.venue or ""),
    ("Casa editorial", lambda p: p.publisher or ""),
    ("ISSN o ISBN", lambda p: p.issn or ""),
    ("Volumen", lambda p: p.volume or ""),
    ("Número", lambda p: p.issue or ""),
    ("Páginas", lambda p: p.pages or ""),
    ("DOI", lambda p: p.doi or ""),
    ("Código de proyecto", lambda p: p.project_code or ""),
    ("Estado del proyecto", lambda p: _label(PROJECT_STATUS_LABELS, p.project_status)),
    ("Director del proyecto", lambda p: p.principal_investigator or ""),
    # Formulario oficial de inicio de proyectos (migración 0010)
    ("Fecha de inicio", lambda p: p.start_date.isoformat() if p.start_date else ""),
    ("Fin previsto", lambda p: p.end_date.isoformat() if p.end_date else (p.end_year or "")),
    ("Grupo de investigación", lambda p: p.research_group or ""),
    ("Campo detallado (CINE)", lambda p: p.cine_field or ""),
    ("Asociado a una red", lambda p: _yes_no(p.in_network, p.network_description)),
    ("Enfoque intercultural", lambda p: _yes_no(p.intercultural_approach, p.intercultural_description)),
    ("Integrantes", _members),
    ("Financiamiento", lambda p: _label(FUNDING_LABELS, p.funding_type)),
    ("Entidad financiadora", lambda p: p.funding_entity or ""),
    ("Fuente", lambda p: _label(SOURCE_LABELS, p.source)),
]
HEADERS = [header for header, _ in COLUMNS]


@dataclass(frozen=True)
class ExportContext:
    """Lo que acompaña al archivo: título, filtros aplicados en palabras y fecha de generación."""

    title: str
    filters: list[str]
    generated_at: datetime


def rows_for(products: Iterable[Product]) -> list[list[object]]:
    return [[getter(product) for _, getter in COLUMNS] for product in products]


def filename(fmt: str, when: datetime) -> str:
    return f"produccion_ecmc_{when:%Y-%m-%d}.{FORMATS[fmt][1]}"


# ---------------------------------------------------------------------------
# CSV (T-HU11-03)
# ---------------------------------------------------------------------------

def to_csv(products: list[Product], _context: ExportContext) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADERS)
    writer.writerows(rows_for(products))
    return ("﻿" + buffer.getvalue()).encode("utf-8")


# ---------------------------------------------------------------------------
# Excel (T-HU11-04)
# ---------------------------------------------------------------------------

def to_xlsx(products: list[Product], context: ExportContext) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Producción"
    sheet.append(HEADERS)
    for row in rows_for(products):
        sheet.append(row)

    header_fill = PatternFill("solid", fgColor="82302A")
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    widths = {"Título": 60, "Autores": 40, "Línea de investigación": 36, "Revista o medio": 36}
    for index, header in enumerate(HEADERS, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = widths.get(header, 18)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions

    info = workbook.create_sheet("Filtros")
    info.append([context.title])
    info["A1"].font = Font(bold=True, size=13)
    info.append([INSTITUTION])
    info.append([f"Generado: {context.generated_at:%d/%m/%Y %H:%M}"])
    info.append([f"Productos: {len(products)}"])
    info.append([])
    info.append(["Filtros aplicados"])
    info["A6"].font = Font(bold=True)
    for line in context.filters or ["Sin filtros: toda la producción publicada."]:
        info.append([line])
    info.column_dimensions["A"].width = 90

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# PDF del historial (T-HU11-05)
# ---------------------------------------------------------------------------

def _entry_meta(product: Product) -> str:
    """Segunda línea de cada obra: tipo y datos de publicación o del proyecto."""
    if product.type == "proyecto":
        parts = [
            "Proyecto de investigación",
            f"Código {product.project_code}" if product.project_code else "",
            _label(PROJECT_STATUS_LABELS, product.project_status),
            f"Director: {product.principal_investigator}" if product.principal_investigator else "",
            (f"Del {product.start_date.isoformat()} al {product.end_date.isoformat()}"
             if product.start_date and product.end_date
             else f"Fin previsto: {product.end_year}" if product.end_year else ""),
            product.research_group or "",
            _label(FUNDING_LABELS, product.funding_type),
            product.funding_entity or "",
        ]
    else:
        edition = ", ".join(x for x in (
            f"vol. {product.volume}" if product.volume else "",
            f"n.º {product.issue}" if product.issue else "",
            f"pp. {product.pages}" if product.pages else "",
        ) if x)
        parts = [
            _label(WORK_TYPE_LABELS, product.work_type) or "Obra de relevancia",
            product.venue or "",
            product.publisher or "",
            edition,
            f"DOI: {product.doi}" if product.doi else "",
        ]
    return " · ".join(part for part in parts if part)


def to_pdf(products: list[Product], context: ExportContext) -> bytes:
    from fpdf import FPDF

    class HistoryPDF(FPDF):
        def header(self):
            self.set_font("DejaVu", "B", 9)
            self.set_text_color(130, 48, 42)
            self.cell(0, 5, "SIMAPCI · " + INSTITUTION, new_x="LMARGIN", new_y="NEXT", align="L")
            self.set_draw_color(130, 48, 42)
            self.line(self.l_margin, self.get_y() + 1, self.w - self.r_margin, self.get_y() + 1)
            self.ln(4)
            self.set_text_color(0, 0, 0)

        def footer(self):
            self.set_y(-12)
            self.set_font("DejaVu", "", 8)
            self.set_text_color(110, 110, 110)
            self.cell(0, 5, f"Generado el {context.generated_at:%d/%m/%Y %H:%M}", align="L")
            self.cell(0, 5, f"Página {self.page_no()} de {{nb}}", align="R")

    pdf = HistoryPDF(format="A4")
    pdf.add_font("DejaVu", "", str(FONTS_DIR / "DejaVuSans.ttf"))
    pdf.add_font("DejaVu", "B", str(FONTS_DIR / "DejaVuSans-Bold.ttf"))
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.set_title(context.title)
    pdf.set_author("SIMAPCI - ECMC")
    pdf.alias_nb_pages()
    pdf.add_page()

    pdf.set_font("DejaVu", "B", 16)
    pdf.multi_cell(0, 8, context.title, new_x="LMARGIN", new_y="NEXT", align="L")
    pdf.set_font("DejaVu", "", 9.5)
    pdf.set_text_color(70, 70, 70)
    count = f"{len(products)} producto" + ("" if len(products) == 1 else "s")
    pdf.multi_cell(0, 5, count + ". Filtros: " + ("; ".join(context.filters) or "ninguno (toda la producción publicada)") + ".",
                   new_x="LMARGIN", new_y="NEXT", align="L")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(3)

    number = 0
    for year, group in groupby(products, key=lambda p: p.year):
        pdf.set_font("DejaVu", "B", 12)
        pdf.set_text_color(130, 48, 42)
        pdf.cell(0, 8, str(year), new_x="LMARGIN", new_y="NEXT", align="L")
        pdf.set_text_color(0, 0, 0)
        for product in group:
            number += 1
            pdf.set_font("DejaVu", "B", 10)
            pdf.multi_cell(0, 5, f"{number}. {product.title}", new_x="LMARGIN", new_y="NEXT", align="L")
            pdf.set_font("DejaVu", "", 9)
            pdf.multi_cell(0, 4.6, "; ".join(product.authors or []), new_x="LMARGIN", new_y="NEXT", align="L")
            pdf.set_text_color(80, 80, 80)
            pdf.multi_cell(0, 4.6, _entry_meta(product) + f" · Línea: {product.research_line}",
                           new_x="LMARGIN", new_y="NEXT", align="L")
            pdf.set_text_color(0, 0, 0)
            pdf.ln(2)

    return bytes(pdf.output())


GENERATORS: dict[str, Callable[[list[Product], ExportContext], bytes]] = {
    "csv": to_csv,
    "xlsx": to_xlsx,
    "pdf": to_pdf,
}


def generate(fmt: str, products: list[Product], context: ExportContext) -> bytes:
    """Archivo en el formato pedido. Nunca se llama con una lista vacía (lo impide el endpoint)."""
    if not products:
        raise ValueError("No se genera un archivo vacío (CA33).")
    content = GENERATORS[fmt](products, context)
    if not content:
        raise RuntimeError("La generación devolvió un archivo vacío.")
    return content
