import io
from datetime import datetime
from typing import Optional
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment


def export_to_excel(
    rows: list[dict],
    title: str,
    column_order: Optional[list[str]] = None,
) -> io.BytesIO:
    """Build an Excel workbook from a list of dicts and return it as a BytesIO stream.

    The first row is a bold title (merged across all columns).  Each dict key
    becomes a column header in the second row, and subsequent rows contain the
    data.  Values are coerced to strings so nothing breaks on None.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]  # Excel sheet name limit

    if not rows:
        ws.cell(row=1, column=1, value="No data available")
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return buf

    keys = column_order or list(rows[0].keys())
    headers = [k.replace("_", " ").title() for k in keys]

    # ── Title row ──────────────────────────────────────────────────────
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(keys))
    title_cell = ws.cell(row=1, column=1, value=title)
    title_cell.font = Font(bold=True, size=14)

    # ── Header row ─────────────────────────────────────────────────────
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=2, column=col_idx, value=header)
        cell.font = Font(bold=True)

    # ── Data rows ──────────────────────────────────────────────────────
    for row_idx, row in enumerate(rows, start=3):
        for col_idx, key in enumerate(keys, start=1):
            raw = row.get(key)
            if isinstance(raw, datetime):
                value = raw.strftime("%Y-%m-%d %H:%M:%S")
            else:
                value = str(raw) if raw is not None else ""
            ws.cell(row=row_idx, column=col_idx, value=value)

    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 10
    ws.column_dimensions["D"].width = 20
    ws.column_dimensions["E"].width = 50
    ws.column_dimensions["F"].width = 14

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
