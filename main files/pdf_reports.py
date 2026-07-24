"""
MODULE 7 (part A): PDF Report Generation
Real-Time Pet Adoption & Rescue Management System
Added in v0.2

Turns any (title, headers, rows) report into a formatted PDF file, so
reports_generation.py can email admins a proper document instead of just
printing a table to the console.

Requires the `reportlab` package: pip install reportlab
"""

import os
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

REPORTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "generated_reports")
REPORTS_DIR = os.path.normpath(REPORTS_DIR)


def _safe_filename(title):
    keep = "".join(c if c.isalnum() or c in (" ", "_", "-") else "" for c in title)
    return keep.strip().replace(" ", "_")


def build_pdf_report(title, headers, rows, subtitle=None):
    """Renders a titled table of `rows` (each a list/tuple matching
    `headers`) to a PDF file in generated_reports/ and returns the file
    path. Any None cell values are shown as '-'."""

    os.makedirs(REPORTS_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{_safe_filename(title)}_{timestamp}.pdf"
    filepath = os.path.join(REPORTS_DIR, filename)

    page_size = landscape(A4) if headers and len(headers) > 4 else A4
    doc = SimpleDocTemplate(
        filepath, pagesize=page_size,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    elements = [Paragraph(title, styles["Title"])]

    if subtitle:
        elements.append(Paragraph(subtitle, styles["Normal"]))
    elements.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles["Normal"]))
    elements.append(Spacer(1, 0.5 * cm))

    if not rows:
        elements.append(Paragraph("No data available for this report.", styles["Normal"]))
    else:
        display_rows = [["-" if cell is None else str(cell) for cell in row] for row in rows]
        table_data = [list(headers)] + display_rows
        table = Table(table_data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f2f2")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ]))
        elements.append(table)

    doc.build(elements)
    return filepath
