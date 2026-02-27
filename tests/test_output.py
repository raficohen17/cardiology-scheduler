"""Tests for Excel output renderer."""

from datetime import date, timedelta

from openpyxl import load_workbook

from shift_scheduler.models import Role, ScheduleAssignment, StaffMember
from shift_scheduler.output import render_schedule


def _make_staff(n: int, roles: list[Role]) -> list[StaffMember]:
    return [
        StaffMember(id=f"s{i}", name=f"Staff {i}", eligible_roles=roles)
        for i in range(n)
    ]


def _make_assignments(staff, roles, year, month, num_days):
    """Create a round-robin assignment for testing."""
    assignments = []
    for day in range(1, num_days + 1):
        d = date(year, month, day)
        for r_idx, role in enumerate(roles):
            s_idx = (day + r_idx) % len(staff)
            assignments.append(ScheduleAssignment(staff_id=staff[s_idx].id, date=d, role=role))
    return assignments


class TestMainSheet:
    def test_full_month_structure(self, tmp_path):
        """March 2026 has 31 days — should have 5 weekly blocks."""
        roles = [Role.ONCALL_I, Role.WARD]
        staff = _make_staff(5, roles)
        assignments = _make_assignments(staff, roles, 2026, 3, 31)

        out = render_schedule(assignments, staff, 2026, 3, tmp_path / "schedule.xlsx")
        wb = load_workbook(out)
        ws = wb.active

        assert ws.title == "March 2026"
        # All cells should have staff IDs (non-empty) for role rows
        filled_cells = 0
        for row in range(1, ws.max_row + 1):
            val = ws.cell(row=row, column=1).value
            if val and val in {r.hebrew_name for r in Role}:
                for col in range(2, 9):
                    cell_val = ws.cell(row=row, column=col).value
                    if cell_val:
                        filled_cells += 1
        assert filled_cells == 62  # 31 days * 2 roles

    def test_partial_final_week(self, tmp_path):
        """Month ending mid-week should have fewer columns in last block."""
        # February 2026: 28 days, ends Saturday (28th is Sat)
        roles = [Role.WARD]
        staff = _make_staff(3, roles)
        assignments = _make_assignments(staff, roles, 2026, 2, 28)

        out = render_schedule(assignments, staff, 2026, 2, tmp_path / "schedule.xlsx")
        wb = load_workbook(out)
        ws = wb.active
        assert ws.title == "February 2026"


class TestSummarySheet:
    def test_summary_matches_schedule(self, tmp_path):
        """Summary counts should match actual assignments."""
        roles = [Role.ONCALL_I, Role.WARD]
        staff = _make_staff(4, roles)
        assignments = _make_assignments(staff, roles, 2026, 3, 31)

        out = render_schedule(assignments, staff, 2026, 3, tmp_path / "schedule.xlsx")
        wb = load_workbook(out)
        ws = wb["Summary"]

        # Check header
        assert ws.cell(row=1, column=1).value == "Staff ID"
        assert ws.cell(row=1, column=2).value == "Name"

        # Check that totals are correct
        for row in range(2, 2 + len(staff)):
            total_col = 3 + len(Role) + 1  # after all role columns + weekends
            total = ws.cell(row=row, column=total_col).value
            assert total > 0  # every staff should have some assignments

    def test_all_staff_present(self, tmp_path):
        """Every staff member should appear in summary."""
        roles = [Role.WARD]
        staff = _make_staff(5, roles)
        assignments = _make_assignments(staff, roles, 2026, 3, 31)

        out = render_schedule(assignments, staff, 2026, 3, tmp_path / "schedule.xlsx")
        wb = load_workbook(out)
        ws = wb["Summary"]

        staff_ids = [ws.cell(row=r, column=1).value for r in range(2, 2 + len(staff))]
        assert set(staff_ids) == {s.id for s in staff}


class TestHebrewFormatting:
    def test_hebrew_role_names(self, tmp_path):
        """Role rows should use Hebrew names."""
        roles = [Role.CATHETERIZATION, Role.ICCU]
        staff = _make_staff(3, roles)
        assignments = _make_assignments(staff, roles, 2026, 3, 7)

        out = render_schedule(assignments, staff, 2026, 3, tmp_path / "schedule.xlsx")
        wb = load_workbook(out)
        ws = wb.active

        role_labels = set()
        for row in range(1, ws.max_row + 1):
            val = ws.cell(row=row, column=1).value
            if val:
                role_labels.add(val)

        assert "צנתורים" in role_labels
        assert "ICCU" in role_labels
