"""Εξαγωγή πινάκων της εφαρμογής σε αρχείο Excel (.xlsx)."""

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

MONEY_FORMAT = '#,##0.00 "€";-#,##0.00 "€"'
PERCENT_FORMAT = "0.0%"
DATE_FORMAT = "DD/MM/YYYY"
DATETIME_FORMAT = "DD/MM/YYYY HH:MM"

# «1.234,56 €» (ελληνικά) ή «€1,234.56» (αγγλικά), με προαιρετικό πρόσημο.
_MONEY_EL = re.compile(r"^([+-]?)(\d{1,3}(?:\.\d{3})*,\d+) €$")
_MONEY_EN = re.compile(r"^([+-]?)€(\d{1,3}(?:,\d{3})*\.\d+)$")
_PERCENT = re.compile(r"^-?\d+(?:\.\d+)?%$")
# Χωρίς μηδενικά μπροστά, ώστε κωδικοί όπως «0012» να μένουν κείμενο.
_INTEGER = re.compile(r"^-?(?:0|[1-9]\d{0,14})$")


def cell_value(value):
    """Μετατρέπει την εμφανιζόμενη τιμή σε (τιμή, μορφή αριθμού) για το Excel."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value, None
    text = str(value).strip()
    if not text or text == "-":
        return text, None
    for pattern, thousands, decimal in ((_MONEY_EL, ".", ","), (_MONEY_EN, ",", ".")):
        match = pattern.match(text)
        if match:
            number = match.group(2).replace(thousands, "").replace(decimal, ".")
            try:
                amount = Decimal(number)
            except InvalidOperation:
                break
            return (-amount if match.group(1) == "-" else amount), MONEY_FORMAT
    if _PERCENT.match(text):
        return Decimal(text[:-1]) / 100, PERCENT_FORMAT
    if _INTEGER.match(text):
        return int(text), None
    for fmt, number_format in (("%d/%m/%Y %H:%M", DATETIME_FORMAT), ("%d/%m/%Y", DATE_FORMAT)):
        try:
            parsed = datetime.strptime(text, fmt)
        except ValueError:
            continue
        return (parsed if number_format == DATETIME_FORMAT else parsed.date()), number_format
    return text, None


def sheet_title(title: str) -> str:
    """Όνομα φύλλου που δέχεται το Excel: έως 31 χαρακτήρες, χωρίς []:*?/\\."""
    cleaned = re.sub(r"[\[\]:*?/\\]", "", title).strip(" '") or "Sheet"
    return cleaned[:31]


def write_xlsx(path: Path, title: str, headings, rows):
    """Γράφει έναν πίνακα σε .xlsx.

    rows είναι λίστα από (τιμές, έντονη_γραμμή)· οι τιμές είναι όπως εμφανίζονται
    στην εφαρμογή και τα ποσά, τα ποσοστά και οι ημερομηνίες γίνονται αριθμοί."""
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title(title)
    bold = Font(bold=True)

    ws.append(list(headings))
    for cell in ws[1]:
        cell.font = bold
    widths = [len(str(h)) for h in headings]

    for values, is_total in rows:
        converted = [cell_value(v) for v in values]
        ws.append([value for value, _ in converted])
        for i, (cell, (_, number_format)) in enumerate(zip(ws[ws.max_row], converted)):
            if number_format:
                cell.number_format = number_format
            if is_total:
                cell.font = bold
            if i < len(widths):
                widths[i] = max(widths[i], len(str(values[i])))

    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = min(max(width + 2, 8), 60)
    ws.freeze_panes = "A2"
    if headings:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headings))}{max(ws.max_row, 1)}"
    wb.save(path)
