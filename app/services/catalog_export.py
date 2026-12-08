"""
File: catalog_export.py
Description: Render del archivo de descarga de la producción consolidada (HU11).
             Ruta e integración: T-HU11-06 (PGPCECMC-88, volumen) y T-HU11-07 (PGPCECMC-89,
             errores e integración), sobre el contrato de docs/hu11-contrato-exportacion.md.

Las filas ya vienen planas y en orden desde `catalog_service.catalog_export_rows` (T-HU11-02,
PGPCECMC-84): un dict por obra con las claves de `EXPORT_COLUMNS`, los autores unidos con «; » y
las citas vacías cuando se desconocen (nunca 0, D-HU09-01). Aquí solo se vuelca ese contenido al
formato pedido. Por ahora se genera CSV; la generación de Excel y PDF es de las tareas 85-87, así
que la ruta responde 501 para esos formatos hasta que entren en `main`.
"""

import csv
import io

from app.services.catalog_service import EXPORT_COLUMNS, ExportRow

# BOM UTF-8: hace que Excel reconozca los acentos al abrir el CSV con doble clic.
BOM = "﻿"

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
}

CSV_HEADER: tuple[str, ...] = tuple(_COLUMN_LABELS[column] for column in EXPORT_COLUMNS)

# Etiquetas legibles para el valor del tipo; el resto de columnas se vuelca tal cual llega.
_TYPE_LABELS = {"publicacion": "Publicación", "proyecto": "Proyecto"}


def catalog_csv(rows: list[ExportRow]) -> str:
    """Arma el CSV completo de la producción filtrada a partir de las filas ya listas.

    Empieza por el BOM UTF-8, luego la cabecera legible y una fila por obra, en el orden de
    `EXPORT_COLUMNS`. El valor del tipo se muestra legible («Publicación»/«Proyecto»); el resto se
    vuelca tal cual (un entero como `year` o `citations` se escribe como número, y un dato ausente
    como celda vacía). El módulo `csv` escapa comillas y saltos de línea dentro de un campo.

    No se llama con una lista vacía: la ruta responde 204 en ese caso (contrato, sección 2). El
    tope de volumen (CatalogExportTooLarge) lo aplica `catalog_export_rows` antes de llegar aquí.
    """
    buffer = io.StringIO()
    # \r\n es el terminador que esperan Excel y la mayoría de lectores de CSV.
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(CSV_HEADER)
    for row in rows:
        writer.writerow(_csv_row(row))
    return BOM + buffer.getvalue()


def _csv_row(row: ExportRow) -> list[str | int]:
    cells: list[str | int] = []
    for column in EXPORT_COLUMNS:
        value = row[column]
        if column == "type":
            cells.append(_TYPE_LABELS.get(value, value))
        else:
            cells.append(value)
    return cells
