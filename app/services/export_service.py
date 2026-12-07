"""
File: export_service.py
Description: Generación de la descarga del catálogo filtrado - HU11 (T-HU11-03 a T-HU11-05). CA31-CA33.

Sigue el contrato del equipo (docs/hu11-contrato-exportacion.md): las filas salen de
`catalog_export_rows` (T-HU11-02, PGPCECMC-84), la misma consulta y el mismo orden que el listado,
con las columnas de EXPORT_COLUMNS. Este módulo solo convierte esas filas en el archivo y pone las
etiquetas legibles, sin cambiar las claves:
- CSV en UTF-8 con BOM, para que Excel muestre bien las tildes.
- Excel (.xlsx) con openpyxl: hoja «Producción» con encabezado fijo y filtros, y hoja «Filtros».
  Los enteros (año, citas) quedan como números.
- PDF con fpdf2, con la plantilla del historial: encabezado institucional, título, filtros
  aplicados, fecha, obras agrupadas por año y número de página. Usa DejaVu Sans (app/assets/fonts)
  para que salgan tildes, eñes y otros caracteres de los títulos.

Lo que el endpoint responde cuando no hay filas (204), cuando son demasiadas (413) o cuando la
generación falla (500, sin trazas) está en app/api/v1/products.py.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from itertools import groupby
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.services.catalog_service import ExportRow

# La fecha del nombre del archivo y del PDF es la de la ECMC (contrato, sección 2). En Windows la
# zona sale del paquete tzdata (requirements.txt); si falta, se usa UTC-5, que es la misma hora
# (Ecuador continental no cambia de horario).
try:
    ECMC_TIMEZONE = ZoneInfo("America/Guayaquil")
except ZoneInfoNotFoundError:
    ECMC_TIMEZONE = timezone(timedelta(hours=-5), "America/Guayaquil")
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


def _label(labels: dict[str, str], value: str | None) -> str:
    return labels.get(value, value) if value else ""


def _yes_no(flag: object) -> str:
    """Red o enfoque intercultural del proyecto: «Sí», «No» o vacío si no se indicó."""
    if flag is True:
        return "Sí"
    return "No" if flag is False else ""


def _with_detail(flag: object, detail: object) -> str:
    answer = _yes_no(flag)
    return f"{answer}: {detail}" if answer == "Sí" and detail else answer


# Columnas del archivo: encabezado y cómo se obtiene el valor de cada fila (CA32). Las claves son
# las de EXPORT_COLUMNS (catalog_service); aquí solo se ponen las etiquetas en español.
COLUMNS: list[tuple[str, Callable[[ExportRow], object]]] = [
    ("Título", lambda r: r["title"]),
    ("Tipo de producto", lambda r: _label(TYPE_LABELS, r["type"])),
    ("Tipo de obra", lambda r: _label(WORK_TYPE_LABELS, r["work_type"])),
    ("Autores", lambda r: r["authors"]),
    ("Año", lambda r: r["year"]),
    ("Línea de investigación", lambda r: r["research_line"]),
    ("Tipo de investigación", lambda r: _label(RESEARCH_TYPE_LABELS, r["research_type"])),
    ("Tipo de afiliación", lambda r: _label(AFFILIATION_LABELS, r["affiliation_type"])),
    ("Revista o medio", lambda r: r["venue"]),
    ("Casa editorial", lambda r: r["publisher"]),
    ("ISSN o ISBN", lambda r: r["issn"]),
    ("Volumen", lambda r: r["volume"]),
    ("Número", lambda r: r["issue"]),
    ("Páginas", lambda r: r["pages"]),
    ("DOI", lambda r: r["doi"]),
    # Vacío si se desconoce, nunca 0 (D-HU09-01)
    ("Citas", lambda r: r["citations"]),
    ("Código de proyecto", lambda r: r["project_code"]),
    ("Estado del proyecto", lambda r: _label(PROJECT_STATUS_LABELS, r["project_status"])),
    ("Director del proyecto", lambda r: r["principal_investigator"]),
    # Formulario oficial de inicio de proyectos (migración 0010)
    ("Fecha de inicio", lambda r: r["start_date"]),
    ("Fin previsto", lambda r: r["end_date"] or r["end_year"]),
    ("Grupo de investigación", lambda r: r["research_group"]),
    ("Campo detallado (CINE)", lambda r: r["cine_field"]),
    ("Asociado a una red", lambda r: _with_detail(r["in_network"], r["network_description"])),
    ("Enfoque intercultural", lambda r: _with_detail(r["intercultural_approach"], r["intercultural_description"])),
    ("Integrantes", lambda r: r["members"]),
    ("Financiamiento", lambda r: _label(FUNDING_LABELS, r["funding_type"])),
    ("Entidad financiadora", lambda r: r["funding_entity"]),
]
HEADERS = [header for header, _ in COLUMNS]


@dataclass(frozen=True)
class ExportContext:
    """Lo que acompaña al archivo: título, filtros aplicados en palabras y fecha de generación."""

    title: str
    filters: list[str]
    generated_at: datetime


def table(rows: Iterable[ExportRow]) -> list[list[object]]:
    return [[getter(row) for _, getter in COLUMNS] for row in rows]


def now() -> datetime:
    """Fecha y hora de generación en la zona horaria de la ECMC."""
    return datetime.now(ECMC_TIMEZONE)


def filename(fmt: str, when: datetime) -> str:
    """«simapci-produccion-AAAAMMDD.<ext>», el nombre del contrato (y de defaultExportFilename)."""
    return f"simapci-produccion-{when:%Y%m%d}.{FORMATS[fmt][1]}"


# ---------------------------------------------------------------------------
# CSV (T-HU11-03)
# ---------------------------------------------------------------------------

def to_csv(rows: list[ExportRow], _context: ExportContext) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADERS)
    writer.writerows(table(rows))
    return ("﻿" + buffer.getvalue()).encode("utf-8")


# ---------------------------------------------------------------------------
# Excel (T-HU11-04)
# ---------------------------------------------------------------------------

def to_xlsx(rows: list[ExportRow], context: ExportContext) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Producción"
    sheet.append(HEADERS)
    for values in table(rows):
        sheet.append(values)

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
    info.append([f"Productos: {len(rows)}"])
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

def _entry_meta(row: ExportRow) -> str:
    """Segunda línea de cada obra: tipo y datos de publicación o del proyecto."""
    if row["type"] == "proyecto":
        period = (f"Del {row['start_date']} al {row['end_date']}" if row["start_date"] and row["end_date"]
                  else f"Fin previsto: {row['end_year']}" if row["end_year"] else "")
        parts = [
            "Proyecto de investigación",
            f"Código {row['project_code']}" if row["project_code"] else "",
            _label(PROJECT_STATUS_LABELS, row["project_status"]),
            f"Director: {row['principal_investigator']}" if row["principal_investigator"] else "",
            period,
            str(row["research_group"]),
            _label(FUNDING_LABELS, row["funding_type"]),
            str(row["funding_entity"]),
        ]
    else:
        edition = ", ".join(x for x in (
            f"vol. {row['volume']}" if row["volume"] else "",
            f"n.º {row['issue']}" if row["issue"] else "",
            f"pp. {row['pages']}" if row["pages"] else "",
        ) if x)
        parts = [
            _label(WORK_TYPE_LABELS, row["work_type"]) or "Obra de relevancia",
            str(row["venue"]),
            str(row["publisher"]),
            edition,
            f"DOI: {row['doi']}" if row["doi"] else "",
        ]
    return " · ".join(part for part in parts if part)


def to_pdf(rows: list[ExportRow], context: ExportContext) -> bytes:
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
    count = f"{len(rows)} producto" + ("" if len(rows) == 1 else "s")
    pdf.multi_cell(0, 5, count + ". Filtros: " + ("; ".join(context.filters) or "ninguno (toda la producción publicada)") + ".",
                   new_x="LMARGIN", new_y="NEXT", align="L")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(3)

    number = 0
    for year, group in groupby(rows, key=lambda r: r["year"]):
        pdf.set_font("DejaVu", "B", 12)
        pdf.set_text_color(130, 48, 42)
        pdf.cell(0, 8, str(year), new_x="LMARGIN", new_y="NEXT", align="L")
        pdf.set_text_color(0, 0, 0)
        for row in group:
            number += 1
            pdf.set_font("DejaVu", "B", 10)
            pdf.multi_cell(0, 5, f"{number}. {row['title']}", new_x="LMARGIN", new_y="NEXT", align="L")
            pdf.set_font("DejaVu", "", 9)
            pdf.multi_cell(0, 4.6, str(row["authors"]), new_x="LMARGIN", new_y="NEXT", align="L")
            pdf.set_text_color(80, 80, 80)
            pdf.multi_cell(0, 4.6, _entry_meta(row) + f" · Línea: {row['research_line']}",
                           new_x="LMARGIN", new_y="NEXT", align="L")
            pdf.set_text_color(0, 0, 0)
            pdf.ln(2)

    return bytes(pdf.output())


GENERATORS: dict[str, Callable[[list[ExportRow], ExportContext], bytes]] = {
    "csv": to_csv,
    "xlsx": to_xlsx,
    "pdf": to_pdf,
}


def generate(fmt: str, rows: list[ExportRow], context: ExportContext) -> bytes:
    """Archivo en el formato pedido. Nunca se llama sin filas (el endpoint responde 204 antes)."""
    if not rows:
        raise ValueError("No se genera un archivo vacío (CA33).")
    content = GENERATORS[fmt](rows, context)
    if not content:
        raise RuntimeError("La generación devolvió un archivo vacío.")
    return content
