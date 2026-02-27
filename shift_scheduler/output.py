"""Excel output renderer."""

from __future__ import annotations

import calendar
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from shift_scheduler.models import Role, ScheduleAssignment, StaffMember

# Hebrew day abbreviations (Sun=א through Sat=ש)
_DAY_HEADERS_HEB = ["א", "ב", "ג", "ד", "ה", "ו", "ש"]
# Python weekday: Monday=0 ... Sunday=6 -> we need Sun first (Israeli week)
_WEEKDAY_TO_IDX = {6: 0, 0: 1, 1: 2, 2: 3, 3: 4, 4: 5, 5: 6}  # Sun=0, Mon=1, ..., Sat=6

HEADER_FONT = Font(bold=True, size=11)
HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
HEADER_FONT_WHITE = Font(bold=True, size=11, color="FFFFFF")
WEEKEND_FILL = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
THIN_BORDER = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)
RTL_ALIGNMENT = Alignment(horizontal="right", readingOrder=2)
CENTER = Alignment(horizontal="center")


def render_schedule(
    assignments: list[ScheduleAssignment],
    staff: list[StaffMember],
    year: int,
    month: int,
    output_path: str | Path,
) -> Path:
    """Render schedule as Excel workbook in department format."""
    output_path = Path(output_path)
    wb = Workbook()

    # Main schedule sheet
    ws_main = wb.active
    ws_main.title = f"{calendar.month_name[month]} {year}"
    _render_main_sheet(ws_main, assignments, year, month)

    # Summary sheet
    ws_summary = wb.create_sheet("Summary")
    _render_summary(ws_summary, assignments, staff)

    wb.save(output_path)
    return output_path


def _render_main_sheet(
    ws, assignments: list[ScheduleAssignment], year: int, month: int
) -> None:
    """Render the main schedule in weekly blocks."""
    num_days = calendar.monthrange(year, month)[1]
    all_dates = [date(year, month, d) for d in range(1, num_days + 1)]

    # Index assignments by (date, role) -> staff_id
    assign_map: dict[tuple[date, Role], str] = {}
    for a in assignments:
        assign_map[(a.date, a.role)] = a.staff_id

    roles = list(Role)
    row = 1

    # Split dates into weeks (Sun-Sat)
    weeks = _split_into_weeks(all_dates)

    for week_dates in weeks:
        # Day header row
        ws.cell(row=row, column=1, value="").font = HEADER_FONT
        for col_offset, d in enumerate(week_dates):
            col = col_offset + 2
            day_idx = _WEEKDAY_TO_IDX[d.weekday()]
            cell = ws.cell(row=row, column=col, value=f"{_DAY_HEADERS_HEB[day_idx]}' {d.day}")
            cell.font = HEADER_FONT_WHITE
            cell.fill = HEADER_FILL
            cell.alignment = CENTER
            cell.border = THIN_BORDER
        row += 1

        # Role rows
        for role in roles:
            cell = ws.cell(row=row, column=1, value=role.hebrew_name)
            cell.font = HEADER_FONT
            cell.alignment = RTL_ALIGNMENT
            cell.border = THIN_BORDER

            for col_offset, d in enumerate(week_dates):
                col = col_offset + 2
                staff_id = assign_map.get((d, role), "")
                cell = ws.cell(row=row, column=col, value=staff_id)
                cell.alignment = RTL_ALIGNMENT
                cell.border = THIN_BORDER

                if d.weekday() in (4, 5):  # Friday, Saturday
                    cell.fill = WEEKEND_FILL
            row += 1

        row += 1  # blank row between weeks

    # Auto-width
    ws.column_dimensions["A"].width = 16
    for col in range(2, 9):
        ws.column_dimensions[get_column_letter(col)].width = 14


def _render_summary(
    ws, assignments: list[ScheduleAssignment], staff: list[StaffMember]
) -> None:
    """Render summary sheet with per-person shift counts."""
    staff_by_id = {s.id: s for s in staff}
    roles = list(Role)

    # Header row
    headers = ["Staff ID", "Name"] + [r.hebrew_name for r in roles] + ["Weekends", "Total"]
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL if col <= 2 else PatternFill()
        cell.alignment = CENTER
        cell.border = THIN_BORDER

    # Count assignments per staff per role
    counts: dict[str, Counter] = defaultdict(Counter)
    weekend_counts: Counter = Counter()
    for a in assignments:
        counts[a.staff_id][a.role] += 1
        if a.date.weekday() in (4, 5):
            weekend_counts[a.staff_id] += 1

    # Data rows
    row = 2
    for s in staff:
        ws.cell(row=row, column=1, value=s.id).border = THIN_BORDER
        ws.cell(row=row, column=2, value=s.name).border = THIN_BORDER
        ws.cell(row=row, column=2).alignment = RTL_ALIGNMENT

        total = 0
        for r_idx, role in enumerate(roles):
            count = counts[s.id][role]
            total += count
            cell = ws.cell(row=row, column=3 + r_idx, value=count)
            cell.alignment = CENTER
            cell.border = THIN_BORDER

        ws.cell(row=row, column=3 + len(roles), value=weekend_counts[s.id]).border = THIN_BORDER
        ws.cell(row=row, column=3 + len(roles)).alignment = CENTER
        ws.cell(row=row, column=4 + len(roles), value=total).border = THIN_BORDER
        ws.cell(row=row, column=4 + len(roles)).alignment = CENTER
        row += 1

    # Auto-width
    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 16
    for col in range(3, 3 + len(roles) + 2):
        ws.column_dimensions[get_column_letter(col)].width = 14


def _split_into_weeks(dates: list[date]) -> list[list[date]]:
    """Split dates into Sun-Sat weeks."""
    if not dates:
        return []

    weeks: list[list[date]] = []
    current_week: list[date] = []

    for d in dates:
        if d.weekday() == 6 and current_week:  # Sunday = new week start
            weeks.append(current_week)
            current_week = []
        current_week.append(d)

    if current_week:
        weeks.append(current_week)

    return weeks
