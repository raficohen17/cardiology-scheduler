"""Tests for request template generation."""

from datetime import date

from openpyxl import load_workbook

from shift_scheduler.models import Role, StaffMember
from shift_scheduler.template import COLUMNS, WEEKEND_FILL, generate_template


def _make_staff(n: int) -> list[StaffMember]:
    return [
        StaffMember(id=f"doc_{i}", name=f"Doctor {i}", eligible_roles=[Role.WARD])
        for i in range(n)
    ]


def test_correct_row_count(tmp_path):
    staff = _make_staff(10)
    out = generate_template(staff, 2026, 3, tmp_path / "template.xlsx")
    wb = load_workbook(out)
    ws = wb.active
    # 10 staff * 31 days + 1 header = 311 rows
    assert ws.max_row == 311


def test_column_headers(tmp_path):
    staff = _make_staff(2)
    out = generate_template(staff, 2026, 4, tmp_path / "template.xlsx")
    wb = load_workbook(out)
    ws = wb.active
    headers = [ws.cell(row=1, column=c).value for c in range(1, len(COLUMNS) + 1)]
    assert headers == COLUMNS


def test_all_status_available(tmp_path):
    staff = _make_staff(3)
    out = generate_template(staff, 2026, 3, tmp_path / "template.xlsx")
    wb = load_workbook(out)
    ws = wb.active
    statuses = [ws.cell(row=r, column=5).value for r in range(2, ws.max_row + 1)]
    assert all(s == "available" for s in statuses)


def test_weekend_highlighting(tmp_path):
    staff = _make_staff(1)
    out = generate_template(staff, 2026, 3, tmp_path / "template.xlsx")
    wb = load_workbook(out)
    ws = wb.active

    weekend_rows = []
    weekday_rows = []
    for row in range(2, ws.max_row + 1):
        d = date.fromisoformat(ws.cell(row=row, column=3).value)
        if d.weekday() in (4, 5):  # Friday, Saturday
            weekend_rows.append(row)
        else:
            weekday_rows.append(row)

    # Weekend rows should have the fill
    for row in weekend_rows:
        fill = ws.cell(row=row, column=1).fill
        assert fill.start_color.rgb == WEEKEND_FILL.start_color.rgb

    # Weekday rows should not
    for row in weekday_rows[:5]:  # spot check first 5
        fill = ws.cell(row=row, column=1).fill
        assert fill.start_color.rgb != WEEKEND_FILL.start_color.rgb or fill.fill_type is None


def test_dates_in_month(tmp_path):
    staff = _make_staff(1)
    out = generate_template(staff, 2026, 2, tmp_path / "template.xlsx")
    wb = load_workbook(out)
    ws = wb.active
    # February 2026 has 28 days
    assert ws.max_row == 29  # 28 + header
    dates = [ws.cell(row=r, column=3).value for r in range(2, ws.max_row + 1)]
    assert dates[0] == "2026-02-01"
    assert dates[-1] == "2026-02-28"
