from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.utils.helpers import generate_unique_filename
from app.utils.logger import get_logger

logger = get_logger("pdf_generator")


def _draw_header_footer(canvas, doc, report_title: str):
    canvas.saveState()
    width, height = letter

    # Top accent bar
    canvas.setFillColor(colors.HexColor("#4F46E5"))
    canvas.rect(0, height - 18, width, 18, stroke=0, fill=1)

    # Footer line & page number
    canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
    canvas.setLineWidth(0.5)
    canvas.line(0.6 * inch, 0.55 * inch, width - 0.6 * inch, 0.55 * inch)

    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(0.6 * inch, 0.38 * inch, f"Automated Email Reporter  |  {report_title[:55]}")
    canvas.drawRightString(width - 0.6 * inch, 0.38 * inch, f"Page {doc.page}")
    canvas.restoreState()


def generate_pdf_report(
    report_title: str,
    reporting_period: str,
    analysis: dict[str, Any],
    charts: list[dict[str, str]],
    reports_dir: str | Path,
    description: str = "",
    include_tables: bool = True,
    company_name: str = "Automated Email Reporter",
) -> tuple[str, str]:
    """Generate a professionally formatted PDF report and return (filename, filepath)."""
    out_dir = Path(reports_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = generate_unique_filename("report", "pdf")
    filepath = out_dir / filename

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=letter,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=report_title,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#4F46E5"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyTextCustom",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=8,
    )

    elements = []
    generated_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    # 1. Branding & Header
    elements.append(Paragraph(f"<b>{company_name}</b>", ParagraphStyle("Brand", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#4F46E5"), spaceAfter=4)))
    elements.append(Paragraph(report_title, title_style))
    meta_line = f"<b>Reporting Period:</b> {reporting_period} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Generated:</b> {generated_ts}"
    elements.append(Paragraph(meta_line, subtitle_style))
    if description:
        elements.append(Paragraph(description, body_style))

    # 2. Executive Summary
    elements.append(Paragraph("Executive Summary", section_style))
    elements.append(Paragraph(analysis.get("executive_summary", "No summary available."), body_style))

    # 3. KPIs Grid
    kpis = analysis.get("kpis", [])
    if kpis:
        elements.append(Paragraph("Key Performance Indicators", section_style))
        kpi_rows = []
        row_buf = []
        for kpi in kpis:
            cell = Paragraph(
                f"<font size=8 color='#64748B'>{kpi['label']}</font><br/><font size=12 color='#0F172A'><b>{kpi['value']}</b></font>",
                body_style,
            )
            row_buf.append(cell)
            if len(row_buf) == 3:
                kpi_rows.append(row_buf)
                row_buf = []
        if row_buf:
            while len(row_buf) < 3:
                row_buf.append("")
            kpi_rows.append(row_buf)

        kpi_table = Table(kpi_rows, colWidths=[2.4 * inch, 2.4 * inch, 2.4 * inch])
        kpi_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ]
            )
        )
        elements.append(kpi_table)
        elements.append(Spacer(1, 12))

    # 4. Numeric Statistical Summary
    num_summary = analysis.get("numeric_summary", [])
    if num_summary:
        elements.append(Paragraph("Statistical Data Analysis", section_style))
        ns_data = [["Column", "Count", "Sum", "Mean", "Min", "Max"]]
        for item in num_summary:
            ns_data.append(
                [
                    str(item["column"])[:24],
                    f"{item['count']:,}",
                    f"{item['sum']:,.2f}",
                    f"{item['mean']:,.2f}",
                    f"{item['min']:,.2f}",
                    f"{item['max']:,.2f}",
                ]
            )
        ns_table = Table(ns_data, colWidths=[1.9 * inch, 0.8 * inch, 1.1 * inch, 1.1 * inch, 1.1 * inch, 1.2 * inch])
        ns_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(ns_table)
        elements.append(Spacer(1, 12))

    # 5. Charts & Visualizations
    valid_charts = [c for c in charts if Path(c["path"]).exists()]
    if valid_charts:
        elements.append(Paragraph("Visualizations", section_style))
        for chart in valid_charts:
            img = Image(chart["path"], width=6.6 * inch, height=3.5 * inch)
            img.hAlign = "CENTER"
            elements.append(img)
            elements.append(Spacer(1, 10))

    # 6. Detailed Dataset Sample Table
    table_cols = analysis.get("table_columns", [])
    table_rows = analysis.get("table_rows", [])
    if include_tables and table_cols and table_rows:
        elements.append(PageBreak())
        elements.append(Paragraph("Detailed Data Records (Sample)", section_style))
        if analysis.get("truncated_rows"):
            elements.append(
                Paragraph(
                    f"<i>Showing first {len(table_rows)} of {analysis.get('total_records', len(table_rows)):,} records.</i>",
                    subtitle_style,
                )
            )
        col_w = (7.2 * inch) / max(len(table_cols), 1)
        data_matrix = [[c[:16] for c in table_cols]] + [
            [cell[:22] for cell in row] for row in table_rows
        ]
        detail_table = Table(data_matrix, colWidths=[col_w] * len(table_cols), repeatRows=1)
        detail_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(detail_table)

    doc.build(
        elements,
        onFirstPage=lambda c, d: _draw_header_footer(c, d, report_title),
        onLaterPages=lambda c, d: _draw_header_footer(c, d, report_title),
    )
    logger.info("Generated PDF report '%s'", filepath)
    return filename, str(filepath)
