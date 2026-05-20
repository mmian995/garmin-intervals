"""
Export Excel - un foglio per attività con tabella intervalli
"""

import io

import openpyxl
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, numbers
)
from openpyxl.utils import get_column_letter


# Colori
GARMIN_BLUE   = "1D6FA4"
GARMIN_DARK   = "1A1A2E"
GARMIN_GRAY   = "5A5A6E"
GARMIN_LIGHT  = "EFF4F9"
RECUPERO_BG   = "FFF8EC"
RECUPERO_TEXT = "B07A00"
CORSA_BG      = "EBF5FF"
ROW_ALT       = "F5F8FC"
SUMMARY_BG    = "1D6FA4"
WHITE         = "FFFFFF"


def export_excel_bytes(attivita: list) -> io.BytesIO:
    """Genera un Excel in memoria e ritorna il BytesIO (per il web)."""
    buf = io.BytesIO()
    _build_workbook(attivita).save(buf)
    buf.seek(0)
    return buf


def export_excel(attivita: list, output_path: str):
    """Genera un Excel su disco (per il CLI)."""
    _build_workbook(attivita).save(output_path)


def _build_workbook(attivita: list):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for idx, act in enumerate(attivita):
        sheet_name = _safe_sheet_name(act["data"], act["nome"], idx + 1)
        ws = wb.create_sheet(title=sheet_name)
        _write_activity_sheet(ws, act)
    return wb


def _write_activity_sheet(ws, act: dict):
    """Scrive i dati di un'attività in un foglio Excel."""

    # --- Intestazione ---
    ws.merge_cells("A1:H1")
    cell_title = ws["A1"]
    cell_title.value = act["nome"]
    cell_title.font = Font(name="Calibri", bold=True, size=14, color=GARMIN_DARK)
    cell_title.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 24

    # Meta info riga 2
    ws.merge_cells("A2:H2")
    tipo_label = act["tipo"].replace("_", " ").capitalize()
    durata_str = _seconds_to_hhmmss(act["durata_s"])
    meta = (
        f"{act['data']}  |  {tipo_label}  |  "
        f"{act['distanza_km']} km  |  {durata_str}  |  ID: {act['id']}"
    )
    cell_meta = ws["A2"]
    cell_meta.value = meta
    cell_meta.font = Font(name="Calibri", size=9, color=GARMIN_GRAY)
    cell_meta.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[2].height = 16

    # Separatore
    ws.row_dimensions[3].height = 6

    # --- Header tabella (riga 4) ---
    headers = [
        "Intervallo", "Tipo fase", "Lap",
        "Tempo", "Tempo cumulato",
        "Distanza (km)", "Passo medio", "PRP medio"
    ]
    col_widths = [12, 16, 6, 10, 16, 14, 13, 13]

    header_fill   = PatternFill("solid", fgColor=GARMIN_BLUE)
    header_font   = Font(name="Calibri", bold=True, size=9, color=WHITE)
    header_align  = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin_side     = Side(style="thin", color="CCCCCC")
    thin_border   = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    for col_i, (h, w) in enumerate(zip(headers, col_widths), start=1):
        cell = ws.cell(row=4, column=col_i, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_align
        cell.border = thin_border
        ws.column_dimensions[get_column_letter(col_i)].width = w

    ws.row_dimensions[4].height = 22

    # --- Righe dati ---
    if not act["splits"]:
        ws.merge_cells("A5:H5")
        ws["A5"].value = "Nessun dato intervalli disponibile"
        ws["A5"].font = Font(color="FF8800", italic=True, size=9)
        return

    for row_i, s in enumerate(act["splits"], start=5):
        dist_str = f"{s['distanza']:.2f}" if s["distanza"] > 0 else "—"

        row_data = [
            s["intervallo"] if s["intervallo"] else "—",
            s["tipo_fase"],
            s["lap"] if s["lap"] else "—",
            s["tempo"],
            s["tempo_cumulato"],
            dist_str,
            s["passo_medio"],
            s["prp_medio"],
        ]

        # Colori riga per tipo fase
        tipo = s["tipo_fase"]
        if "Recupero" in tipo:
            row_fill = PatternFill("solid", fgColor=RECUPERO_BG)
            tipo_font_color = RECUPERO_TEXT
        elif "Corsa" in tipo or "Intervallo" in tipo:
            row_fill = PatternFill("solid", fgColor=CORSA_BG if row_i % 2 == 0 else WHITE)
            tipo_font_color = GARMIN_BLUE
        else:
            row_fill = PatternFill("solid", fgColor=ROW_ALT if row_i % 2 == 0 else WHITE)
            tipo_font_color = GARMIN_DARK

        for col_i, val in enumerate(row_data, start=1):
            cell = ws.cell(row=row_i, column=col_i, value=val)
            cell.fill = row_fill
            cell.font = Font(
                name="Calibri",
                size=9,
                color=tipo_font_color if col_i == 2 else GARMIN_DARK,
                bold=(col_i == 2)
            )
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border

        ws.row_dimensions[row_i].height = 18

    # --- Riga riepilogo ---
    summary_row = len(act["splits"]) + 5
    summary_data = _build_summary_row(act["splits"])
    summary_fill = PatternFill("solid", fgColor=SUMMARY_BG)
    summary_font = Font(name="Calibri", bold=True, size=9, color=WHITE)

    for col_i, val in enumerate(summary_data, start=1):
        cell = ws.cell(row=summary_row, column=col_i, value=val)
        cell.fill = summary_fill
        cell.font = summary_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    ws.row_dimensions[summary_row].height = 20

    # Freeze header
    ws.freeze_panes = "A5"


def _build_summary_row(splits: list) -> list:
    dist_tot = sum(s["distanza"] for s in splits if s["distanza"])
    tempo_tot = splits[-1]["tempo_cumulato"] if splits else "—"
    passo_medio = _weighted_avg_pace(splits)
    return [
        "Riepilogo", "—", "—",
        tempo_tot, tempo_tot,
        f"{dist_tot:.2f}",
        passo_medio, "—"
    ]


def _weighted_avg_pace(splits: list) -> str:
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


def _safe_sheet_name(data: str, nome: str, idx: int) -> str:
    """Crea nome foglio valido per Excel (max 31 char, no caratteri speciali)."""
    import re
    # Prendi solo la data (es. "12/05/2025")
    data_short = data[:10].replace("/", "-") if data else f"Att{idx}"
    combined = f"{idx}_{data_short}"
    # Rimuovi caratteri non permessi
    safe = re.sub(r'[\\/*?:\[\]]', '', combined)
    return safe[:31]


def _seconds_to_hhmmss(seconds: float) -> str:
    if not seconds or seconds <= 0:
        return "0:00:00"
    s = int(seconds)
    h = s // 3600
    m = (s % 3600) // 60
    sec = s % 60
    return f"{h}:{m:02d}:{sec:02d}"
