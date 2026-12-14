"""
File: catalog_export.py
Description: Render del archivo de descarga de la producción consolidada (HU11) en cada formato:
             CSV (T-HU11-03, PGPCECMC-85), Excel/.xlsx (T-HU11-04, PGPCECMC-86) y PDF (T-HU11-05,
             PGPCECMC-87), sobre el contrato de docs/hu11-contrato-exportacion.md. La ruta, los
             errores, el volumen y la integración son T-HU11-06/07 (PGPCECMC-88, 89).

Las filas ya vienen planas y en orden desde `catalog_service.catalog_export_rows` (T-HU11-02,
PGPCECMC-84): un dict por obra con las claves de `EXPORT_COLUMNS`, los autores unidos con «; » y
las citas vacías cuando se desconocen (nunca 0, D-HU09-01). Aquí solo se vuelca ese contenido al
formato pedido; `render_export` elige el generador según `format`.
"""

import csv
import io
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fpdf import FPDF
from openpyxl import Workbook

from app.services.catalog_service import CatalogCriteria, EXPORT_COLUMNS, ExportRow

# D-22: la fecha del archivo es la de Ecuador (contrato, sección 2), no la UTC del servidor. Sin la
# base de zonas horarias (Windows sin tzdata) se usa UTC-5, que es la misma: Ecuador no cambia de hora.
try:
    ECMC_TIMEZONE = ZoneInfo("America/Guayaquil")
except ZoneInfoNotFoundError:
    ECMC_TIMEZONE = timezone(timedelta(hours=-5), "America/Guayaquil")


def export_date() -> date:
    """Fecha de generación de la descarga en Ecuador, para el nombre del archivo y el PDF."""
    return datetime.now(ECMC_TIMEZONE).date()


# BOM UTF-8: hace que Excel reconozca los acentos al abrir el CSV con doble clic.
BOM = "﻿"

# Cabeceras del 200 por formato (contrato, sección «Cabeceras del 200»). La extensión del archivo
# coincide con el valor de `format`.
EXPORT_MEDIA_TYPES: dict[str, str] = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}

# Encabezados legibles por columna, en el mismo orden que EXPORT_COLUMNS (contrato, sección 3).
_COLUMN_LABELS: dict[str, str] = {
    "type": "Tipo",
    "title": "Título",
    "authors": "Autores",
    "year": "Año",
    "research_line": "Línea de investigación",
    "venue": "Revista o congreso",
    "doi": "DOI",
    "work_type": "Tipo de obra",
    "issn": "ISSN",
    "publisher": "Editorial",
    "volume": "Volumen",
    "issue": "Número",
    "pages": "Páginas",
    "research_type": "Tipo de investigación",
    "affiliation_type": "Afiliación",
    "project_code": "Código del proyecto",
    "project_status": "Estado del proyecto",
    "principal_investigator": "Investigador principal",
    "end_year": "Año de fin",
    "citations": "Citas",
    # D-27: formato oficial de proyecto
    "funding_type": "Tipo de financiamiento",
    "funding_entity": "Entidad financiadora",
    "start_date": "Fecha de inicio",
    "end_date": "Fecha de fin",
    "research_group": "Grupo de investigación",
    "cine_field": "Campo CINE",
    "in_network": "En red",
    "network_description": "Descripción de la red",
    "intercultural_approach": "Enfoque intercultural",
    "intercultural_description": "Descripción del enfoque intercultural",
    "members": "Integrantes",
}

CSV_HEADER: tuple[str, ...] = tuple(_COLUMN_LABELS[column] for column in EXPORT_COLUMNS)

# Etiquetas legibles para el valor del tipo; el resto de columnas se vuelca tal cual llega.
_TYPE_LABELS = {"publicacion": "Publicación", "proyecto": "Proyecto"}
# D-27: el tipo de financiamiento con el texto del formulario, y los sí/no del formato de proyecto.
_FUNDING_LABELS = {
    "interno": "Interno (Yachay Tech)",
    "externo": "Externo",
    "cooperacion": "Cooperación interinstitucional",
    "sin_financiamiento": "Sin financiamiento",
}


def render_export(
    export_format: str,
    rows: list[ExportRow],
    filters: CatalogCriteria,
) -> tuple[str | bytes, str, str]:
    """Genera el archivo en el formato pedido y devuelve (contenido, media_type, extensión).

    No se llama con una lista vacía ni con un formato no soportado: la ruta responde 204 sin filas
    y la validación de FastAPI rechaza (422) cualquier `format` fuera de csv|xlsx|pdf.
    """
    if export_format == "csv":
        return catalog_csv(rows), EXPORT_MEDIA_TYPES["csv"], "csv"
    if export_format == "xlsx":
        return catalog_xlsx(rows), EXPORT_MEDIA_TYPES["xlsx"], "xlsx"
    if export_format == "pdf":
        return catalog_pdf(rows, filters), EXPORT_MEDIA_TYPES["pdf"], "pdf"
    raise ValueError(f"Formato de exportación no soportado: {export_format!r}")


def _row_cells(row: ExportRow) -> list[str | int]:
    """Los valores de una fila en el orden de EXPORT_COLUMNS, con el tipo ya legible."""
    cells: list[str | int] = []
    for column in EXPORT_COLUMNS:
        value = row[column]
        if column == "type":
            value = _TYPE_LABELS.get(value, value)
        elif column == "funding_type":
            value = _FUNDING_LABELS.get(value, value)
        elif isinstance(value, bool):
            value = "Sí" if value else "No"
        cells.append(value)
    return cells


def catalog_csv(rows: list[ExportRow]) -> str:
    """CSV completo: BOM, cabecera legible y una fila por obra, en el orden de EXPORT_COLUMNS.

    Un entero (`year`, `citations` cuando se conoce) se escribe como número y un dato ausente como
    celda vacía. El módulo `csv` escapa comillas y saltos de línea dentro de un campo; el terminador
    \\r\\n es el que esperan Excel y la mayoría de lectores.
    """
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(CSV_HEADER)
    for row in rows:
        writer.writerow(_row_cells(row))
    return BOM + buffer.getvalue()


def catalog_xlsx(rows: list[ExportRow]) -> bytes:
    """Libro de Excel (.xlsx) con una hoja: la cabecera legible y una fila por obra.

    Las mismas columnas y el mismo orden que el CSV. Los enteros (`year`, `end_year` y `citations`
    cuando se conoce) quedan como números en Excel; un dato ausente, como celda vacía (T-HU11-04).
    """
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Producción"
    sheet.append(list(CSV_HEADER))
    for row in rows:
        sheet.append(_row_cells(row))
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


# --- PDF (T-HU11-05, PGPCECMC-87) -------------------------------------------------------------

# Columnas del PDF: un subconjunto legible (no las 20 del dato crudo), porque es un documento para
# leer, no para procesar. (clave_or_callable, encabezado, ancho mm). Apaisado A4 ≈ 277 mm útiles.
_PDF_COLUMNS: tuple[tuple[str, str, float], ...] = (
    ("type", "Tipo", 20),
    ("title", "Título", 78),
    ("authors", "Autores", 52),
    ("year", "Año", 12),
    ("_source", "Revista / Código", 50),
    ("doi", "DOI", 50),
    ("citations", "Citas", 15),
)

# D-26: el PDF usa DejaVu Sans (app/assets/fonts, licencia libre en LICENSE-DejaVu.txt), que tiene
# griego, cirílico y los signos matemáticos y tipográficos. Con las fuentes core de fpdf2 (solo
# latin-1), esos caracteres salían como «?»: 11 de las 1015 obras de la base consolidada.
FONTS_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
PDF_FONT = "DejaVu"

# Caracteres de formato invisibles (espacio de ancho cero, marcas de dirección) que llegan pegados
# desde otras fuentes: no se ven en pantalla y en el PDF ocuparían un hueco.
_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2060\ufeff"))


def _pdf_text(text: object) -> str:
    """Texto de una celda del PDF, tal cual llega, sin los caracteres de formato invisibles."""
    return str(text).translate(_INVISIBLE)


def _filters_label(filters: CatalogCriteria) -> str:
    """Los filtros aplicados en una línea, para que el PDF se explique solo (contrato, sección 4)."""
    partes: list[str] = []
    if filters.q:
        partes.append(f"texto «{filters.q}»")
    if filters.product_type:
        partes.append(f"tipo {filters.product_type}")
    if filters.research_line:
        partes.append(f"línea «{filters.research_line}»")
    if filters.year_from or filters.year_to:
        partes.append(f"años {filters.year_from or '…'}–{filters.year_to or '…'}")
    if filters.owner_id:
        partes.append("un profesor")
    return "; ".join(partes) if partes else "sin filtros (toda la producción verificada)"


def _pdf_cell(row: ExportRow, key: str) -> str:
    if key == "type":
        return _pdf_text(_TYPE_LABELS.get(row["type"], row["type"]))
    if key == "_source":
        # Para una publicación, la revista o congreso; para un proyecto, su código.
        return _pdf_text(row["venue"] or row["project_code"])
    return _pdf_text(row[key])


def catalog_pdf(rows: list[ExportRow], filters: CatalogCriteria) -> bytes:
    """PDF apaisado de la producción filtrada: título, fecha, filtros aplicados y una tabla con las
    columnas clave (T-HU11-05). Incluye los filtros para que el documento se explique solo."""
    pdf = FPDF(orientation="L", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_font(PDF_FONT, "", str(FONTS_DIR / "DejaVuSans.ttf"))
    pdf.add_font(PDF_FONT, "B", str(FONTS_DIR / "DejaVuSans-Bold.ttf"))
    pdf.add_page()

    pdf.set_font(PDF_FONT, "B", 14)
    pdf.cell(0, 8, "Producción científica verificada — ECMC", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(PDF_FONT, "", 9)
    pdf.cell(0, 5, f"Generado el {export_date():%d/%m/%Y} · {len(rows)} obra(s)", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 5, _pdf_text(f"Filtros: {_filters_label(filters)}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font(PDF_FONT, "", 8)
    with pdf.table(col_widths=tuple(width for _, _, width in _PDF_COLUMNS), line_height=5) as table:
        table.row([header for _, header, _ in _PDF_COLUMNS])  # primera fila = cabecera
        for row in rows:
            table.row([_pdf_cell(row, key) for key, _, _ in _PDF_COLUMNS])

    return bytes(pdf.output())
