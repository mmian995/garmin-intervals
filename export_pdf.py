"""
Export PDF - una pagina per attività con tabella intervalli
"""

import io

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph,
    Spacer, PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT


# Palette colori Garmin-inspired
GARMIN_BLUE = colors.HexColor("#1D6FA4")
GARMIN_DARK = colors.HexColor("#1A1A2E")
GARMIN_GRAY = colors.HexColor("#5A5A6E")
GARMIN_LIGHT = colors.HexColor("#EFF4F9")
GARMIN_ROW_ALT = colors.HexColor("#F5F8FC")
RECUPERO_BG = colors.HexColor("#FFF8EC")
RECUPERO_TEXT = colors.HexColor("#B07A00")
CORSA_BG = colors.HexColor("#EBF5FF")
CORSA_TEXT = colors.HexColor("#1D6FA4")
SUMMARY_BG = colors.HexColor("#1D6FA4")


def export_pdf_bytes(attivita: list) -> io.BytesIO:
    """Genera un PDF in memoria e ritorna il BytesIO (per il web)."""
    buf = io.BytesIO()
    _build_pdf(attivita, buf)
    buf.seek(0)
    return buf


def export_pdf(attivita: list, output_path: str):
    """Genera un PDF su disco (per il CLI)."""
    _build_pdf(attivita, output_path)


def _build_pdf(attivita: list, dest):
    """Costruisce il documento PDF verso dest (path stringa o file-like object)."""
    doc = SimpleDocTemplate(
        dest,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm
    )

    styles = _build_styles()
    story = []

    for idx, act in enumerate(attivita):
        story += _build_activity_header(act, styles)
        story.append(Spacer(1, 0.4 * cm))

        if act["splits"]:
            story.append(_build_splits_table(act["splits"]))
        else:
            story.append(Paragraph(
                "Nessun dato intervalli disponibile per questa attività.",
                styles["warning"]
            ))

        if idx < len(attivita) - 1:
            story.append(PageBreak())

    doc.build(story)


def _build_styles():
    base = getSampleStyleSheet()

    styles = {
        "title": ParagraphStyle(
            "title",
            parent=base["Normal"],
            fontSize=18,
            textColor=GARMIN_DARK,
            fontName="Helvetica-Bold",
            spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            "subtitle",
            parent=base["Normal"],
            fontSize=10,
            textColor=GARMIN_GRAY,
            fontName="Helvetica",
            spaceAfter=4,
        ),
        "meta": ParagraphStyle(
            "meta",
            parent=base["Normal"],
            fontSize=9,
            textColor=GARMIN_GRAY,
            fontName="Helvetica",
        ),
        "warning": ParagraphStyle(
            "warning",
            parent=base["Normal"],
            fontSize=10,
            textColor=colors.orange,
            fontName="Helvetica-Oblique",
        ),
    }
    return styles


def _build_activity_header(act: dict, styles: dict):
    """Costruisce l'intestazione dell'attività con box colorato."""
    elements = []

    # Titolo
    elements.append(Paragraph(act["nome"], styles["title"]))

    # Sottotitolo con meta dati
    tipo_label = act["tipo"].replace("_", " ").capitalize()
    durata_str = _seconds_to_hhmmss(act["durata_s"])
    meta = (
        f"<font color='#1D6FA4'><b>{act['data']}</b></font>"
        f"&nbsp;&nbsp;|&nbsp;&nbsp;{tipo_label}"
        f"&nbsp;&nbsp;|&nbsp;&nbsp;{act['distanza_km']} km"
        f"&nbsp;&nbsp;|&nbsp;&nbsp;{durata_str}"
        f"&nbsp;&nbsp;|&nbsp;&nbsp;ID: {act['id']}"
    )
    elements.append(Paragraph(meta, styles["subtitle"]))

    return elements


def _build_splits_table(splits: list) -> Table:
    """
    Costruisce la tabella degli intervalli.
    """
    headers = [
        "Intervallo", "Tipo fase", "Lap",
        "Tempo", "Tempo cumulato",
        "Distanza (km)", "Passo medio", "PRP medio"
    ]

    rows = [headers]

    for s in splits:
        # Distanza: mostra 2 decimali o "—" se zero
        dist_str = f"{s['distanza']:.2f}" if s['distanza'] > 0 else "—"

        rows.append([
            str(s["intervallo"]) if s["intervallo"] else "—",
            s["tipo_fase"],
            str(s["lap"]) if s["lap"] else "—",
            s["tempo"],
            s["tempo_cumulato"],
            dist_str,
            s["passo_medio"],
            s["prp_medio"],
        ])

    # Riga riepilogo se ci sono splits
    if splits:
        rows.append(_build_summary_row(splits))

    col_widths = [2.0*cm, 2.8*cm, 1.5*cm, 2.0*cm, 2.8*cm, 2.5*cm, 2.3*cm, 2.3*cm]

    table = Table(rows, colWidths=col_widths, repeatRows=1)
    table.setStyle(_build_table_style(rows))

    return table


def _build_summary_row(splits: list) -> list:
    """Riga riepilogo finale."""
    # Distanza totale
    dist_tot = sum(s["distanza"] for s in splits if s["distanza"])
    # Tempo totale (ultimo tempo cumulato)
    tempo_tot = splits[-1]["tempo_cumulato"] if splits else "—"
    # Passo medio pesato sulla distanza
    passo_medio = _weighted_avg_pace(splits)

    return [
        "Riepilogo", "—", "—",
        tempo_tot, tempo_tot,
        f"{dist_tot:.2f}",
        passo_medio,
        "—"
    ]


def _weighted_avg_pace(splits: list) -> str:
    """Calcola passo medio pesato sulla distanza (solo fasi corsa)."""
    total_dist = 0
    total_time = 0

    for s in splits:
        if s["distanza"] > 0 and s["passo_medio"] != "—":
            try:
                parts = s["passo_medio"].split(":")
                pace_s = int(parts[0]) * 60 + int(parts[1])
                dist = s["distanza"]
                total_dist += dist
                total_time += pace_s * dist
            except Exception:
                pass

    if total_dist == 0:
        return "—"
    avg_s = total_time / total_dist
    m = int(avg_s // 60)
    s = int(avg_s % 60)
    return f"{m}:{s:02d}"


def _build_table_style(rows: list) -> TableStyle:
    """Stile tabella con righe alternate e colori per tipo fase."""
    style_commands = [
        # Header
        ("BACKGROUND", (0, 0), (-1, 0), GARMIN_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

        # Dati
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("ALIGN", (0, 1), (-1, -1), "CENTER"),
        ("VALIGN", (0, 1), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 1), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 5),

        # Bordi
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("LINEBELOW", (0, 0), (-1, 0), 1.5, GARMIN_BLUE),
    ]

    # Colorazione righe per tipo fase
    for i, row in enumerate(rows[1:], start=1):
        is_last = (i == len(rows) - 1)

        if is_last:
            # Riga riepilogo
            style_commands += [
                ("BACKGROUND", (0, i), (-1, i), GARMIN_BLUE),
                ("TEXTCOLOR", (0, i), (-1, i), colors.white),
                ("FONTNAME", (0, i), (-1, i), "Helvetica-Bold"),
                ("LINEABOVE", (0, i), (-1, i), 1.5, GARMIN_DARK),
            ]
        else:
            tipo = row[1] if len(row) > 1 else ""
            if "Recupero" in tipo:
                style_commands.append(("BACKGROUND", (0, i), (-1, i), RECUPERO_BG))
                style_commands.append(("TEXTCOLOR", (1, i), (1, i), RECUPERO_TEXT))
            elif "Corsa" in tipo or "Intervallo" in tipo:
                style_commands.append(("BACKGROUND", (0, i), (-1, i), CORSA_BG if i % 2 == 0 else colors.white))
            else:
                style_commands.append(("BACKGROUND", (0, i), (-1, i), GARMIN_ROW_ALT if i % 2 == 0 else colors.white))

    return TableStyle(style_commands)


def _seconds_to_hhmmss(seconds: float) -> str:
    if not seconds or seconds <= 0:
        return "0:00:00"
    s = int(seconds)
    h = s // 3600
    m = (s % 3600) // 60
    sec = s % 60
    return f"{h}:{m:02d}:{sec:02d}"
