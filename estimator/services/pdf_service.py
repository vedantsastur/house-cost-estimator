"""
PDF report generation using ReportLab (pure Python; works on Windows without GTK).

WeasyPrint requires GObject/Pango (GTK). This project uses ReportLab for portability.
"""

from io import BytesIO

from django.utils import timezone
from django.utils.html import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from estimator.models import Estimate


def _money(n) -> str:
    """Format currency without Unicode rupee (Helvetica has limited glyphs)."""
    if n is None:
        return "—"
    try:
        return f"INR {float(n):,.2f}"
    except (TypeError, ValueError):
        return str(n)


def render_estimate_pdf(estimate: Estimate) -> bytes:
    """
    Render a PDF report for an estimate.

    Returns raw PDF bytes suitable for HttpResponse or email attachment.
    """
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        name="Title",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=12,
    )
    h2_style = ParagraphStyle(
        name="H2",
        parent=styles["Heading2"],
        fontSize=12,
        spaceBefore=14,
        spaceAfter=8,
    )
    body = styles["Normal"]
    body.leading = 14

    story = []
    story.append(Paragraph(escape(estimate.title), title_style))
    updated = timezone.localtime(estimate.updated_at)
    story.append(
        Paragraph(
            escape(
                f"Generated {updated.strftime('%Y-%m-%d %H:%M')} — User: {estimate.user.get_username()}"
            ),
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 0.4 * cm))

    story.append(Paragraph("Summary", h2_style))
    summary_data = [
        ["Built-up area (sq ft)", _money(estimate.built_up_sqft)],
        ["Cost per sq ft", _money(estimate.cost_per_sqft)],
        ["Total estimate", _money(estimate.total_cost)],
        ["Construction time (days)", str(estimate.construction_days)],
    ]
    if estimate.budget_recommendation_sqft is not None:
        summary_data.append(
            ["Budget — suggested max plot (sq ft)", _money(estimate.budget_recommendation_sqft)],
        )
    t1 = Table(summary_data, colWidths=[8 * cm, 8 * cm])
    t1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t1)
    story.append(Spacer(1, 0.3 * cm))

    story.append(Paragraph("Inputs", h2_style))
    inputs_data = [
        ["Plot (sq ft)", _money(estimate.plot_sqft)],
        ["Floors", str(estimate.num_floors)],
        [
            "Bedrooms / Kitchens / Bathrooms",
            f"{estimate.bedrooms} / {estimate.kitchens} / {estimate.bathrooms}",
        ],
        ["Quality", estimate.get_quality_display()],
        ["Location", estimate.location.city_name],
        ["Cement", estimate.cement.name],
        ["Steel", estimate.steel.name],
        ["Flooring", estimate.flooring.name],
    ]
    if estimate.budget_amount is not None:
        inputs_data.append(["Budget", _money(estimate.budget_amount)])
    t2 = Table(inputs_data, colWidths=[8 * cm, 8 * cm])
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.Color(0.95, 0.95, 0.95)),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t2)

    if estimate.notes:
        story.append(Spacer(1, 0.3 * cm))
        story.append(Paragraph("Notes", h2_style))
        notes_html = escape(str(estimate.notes)).replace("\n", "<br/>")
        story.append(Paragraph(notes_html, body))

    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph("Cost breakdown", h2_style))
    lines = list(estimate.breakdown_lines.all().order_by("sort_order", "pk"))
    bd_data = [["Category", "Amount"]]
    for line in lines:
        bd_data.append([line.label, _money(line.amount)])
    t3 = Table(bd_data, colWidths=[10 * cm, 6 * cm])
    t3.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d6efd")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t3)

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


def render_estimate_pdf_buffer(estimate: Estimate) -> BytesIO:
    """Return PDF as BytesIO for email attachments."""
    buf = BytesIO(render_estimate_pdf(estimate))
    buf.seek(0)
    return buf
