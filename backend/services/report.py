"""PDF report generation (reportlab, server-side)."""

from __future__ import annotations

import html
from io import BytesIO
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (  # noqa: F401
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    Image,
    Flowable,
)

ACCENT = colors.HexColor("#6B1F2A")
GOLD = colors.HexColor("#B08D57")
INK = colors.HexColor("#1A1A1A")
LOGO_PATH = Path(__file__).resolve().parents[1] / "assets" / "stratiq-logo.png"


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(html.escape(str(text)).replace("\n", "<br/>"), style)


def build_executive_pdf(analysis: dict[str, Any], dataset_id: str) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="STRATIQ Executive Report",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("title", parent=styles["Title"], textColor=ACCENT, fontSize=20, spaceAfter=6)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=ACCENT, fontSize=13, spaceBefore=12, spaceAfter=4)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9, leading=12)
    small = ParagraphStyle("small", parent=body, fontSize=8, textColor=colors.HexColor("#444444"))

    story: list[Flowable] = []
    if LOGO_PATH.exists():
        story.append(Image(str(LOGO_PATH), width=16 * mm, height=16 * mm))
        story.append(Spacer(1, 4))
    story += [
        _p("STRATIQ — Executive Report", title_style),
        _p(f"Dataset: {dataset_id}", small),
        Spacer(1, 8),
    ]

    health = analysis.get("health", {})
    story += [_p("Business Health", h2), _p(f"{health.get('score')} — {health.get('status')}", body)]

    kpis = analysis.get("kpis", {})
    derived = kpis.get("derived", {})
    if derived:
        story += [_p("Key Performance Indicators", h2)]
        rows = [[_p("Metric", body), _p("Value", body)]]
        labels = {"revenue": "Revenue", "expenses": "Expenses", "profit": "Profit", "profit_margin_pct": "Profit Margin (%)"}
        for key, value in derived.items():
            rows.append([_p(labels.get(key, key), body), _p(f"{value:,.2f}", body)])
        table = Table(rows, colWidths=[100 * mm, 60 * mm])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F0EC")]),
        ]))
        story.append(table)

    insights = analysis.get("insights", [])
    if insights:
        story += [_p("Insights", h2)]
        for item in insights[:10]:
            story.append(_p(f"• {item.get('title')}: {item.get('finding')}", body))

    risk = analysis.get("risk", {})
    if risk:
        story += [_p("Risk Assessment", h2)]
        story.append(_p(f"Score {risk.get('score')}/100 — {risk.get('level')}. Components: {risk.get('components')}", body))

    anomalies = analysis.get("anomalies", [])
    if anomalies:
        story += [_p("Anomalies", h2)]
        for item in anomalies[:10]:
            story.append(_p(f"• {item.get('metric')} @ {item.get('period')}: observed {item.get('observed')} vs baseline {item.get('expected_baseline')} (z={item.get('z_score')})", body))

    forecast = analysis.get("forecast", {})
    if forecast.get("available"):
        story += [_p("Forecast", h2)]
        for point in forecast.get("forecast", [])[:3]:
            story.append(_p(f"Step {point.get('step')}: {point.get('value')} (range {point.get('lower')}–{point.get('upper')})", body))
        story.append(_p(forecast.get("limitations", ""), small))

    recommendations = analysis.get("recommendations", [])
    if recommendations:
        story += [_p("Recommendations", h2)]
        for item in recommendations[:10]:
            story.append(_p(f"• {item.get('action')} — {item.get('rationale')}", body))

    story.append(Spacer(1, 16))
    story.append(_p("STRATIQ produces deterministic analytics from the uploaded data. AI-assisted explanations, where used, do not alter these figures.", small))

    doc.build(story)
    return buffer.getvalue()
