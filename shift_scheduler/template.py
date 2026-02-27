"""Request template generator."""

from __future__ import annotations

import calendar
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from shift_scheduler.models import StaffMember

WEEKEND_FILL = PatternFill(start_color="FFE0E0", end_color="FFE0E0", fill_type="solid")
HEADER_FONT = Font(bold=True)
HEADER_FILL = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")

COLUMNS = ["staff_id", "name", "date", "day_of_week", "status", "preferred", "notes"]
DAY_NAMES_HEB = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def generate_template(
    staff: list[StaffMember],
    year: int,
    month: int,
    output_path: str | Path,
) -> Path:
    """Generate a blank Excel request template for a given month."""
    output_path = Path(output_path)
    num_days = calendar.monthrange(year, month)[1]
    dates = [date(year, month, d) for d in range(1, num_days + 1)]

    wb = Workbook()
    ws = wb.active
    ws.title = f"Requests {year}-{month:02d}"

    # Headers
    for col_idx, header in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center")

    # Data rows
    row = 2
    for member in staff:
        for d in dates:
            ws.cell(row=row, column=1, value=member.id)
            ws.cell(row=row, column=2, value=member.name)
            ws.cell(row=row, column=3, value=d.isoformat())
            ws.cell(row=row, column=4, value=d.strftime("%A"))
            ws.cell(row=row, column=5, value="available")
            ws.cell(row=row, column=6, value="no")
            ws.cell(row=row, column=7, value="")

            # Highlight weekends (Friday=4, Saturday=5 in weekday())
            if d.weekday() in (4, 5):
                for col in range(1, len(COLUMNS) + 1):
                    ws.cell(row=row, column=col).fill = WEEKEND_FILL

            row += 1

    # Auto-width columns
    for col_idx, header in enumerate(COLUMNS, start=1):
        ws.column_dimensions[chr(64 + col_idx)].width = max(len(header) + 4, 14)

    wb.save(output_path)
    return output_path
