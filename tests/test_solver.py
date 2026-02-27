"""Tests for the CP-SAT schedule solver."""

from collections import Counter
from datetime import date, timedelta

import pytest

from shift_scheduler.models import (
    DayRequest,
    RequestType,
    Role,
    StaffMember,
)
from shift_scheduler.solver import solve_schedule


def _make_dates(start: date, n: int) -> list[date]:
    return [start + timedelta(days=i) for i in range(n)]


def _make_staff(n: int, roles: list[Role]) -> list[StaffMember]:
    return [
        StaffMember(id=f"s{i}", name=f"Staff {i}", eligible_roles=roles)
        for i in range(n)
    ]


def _available_requests(staff, dates):
    return [
        DayRequest(staff_id=s.id, date=d, request_type=RequestType.AVAILABLE)
        for s in staff
        for d in dates
    ]


class TestHardConstraints:
    def test_feasible_small_instance(self):
        """5 staff, 2 roles, 7 days — should find valid schedule."""
        roles = [Role.ONCALL_I, Role.WARD]
        staff = _make_staff(5, roles)
        dates = _make_dates(date(2026, 3, 1), 7)
        requests = _available_requests(staff, dates)

        result = solve_schedule(staff, roles, dates, requests, time_limit_seconds=10)
        assert result.feasible
        assert len(result.assignments) == 14  # 2 roles * 7 days

        # No double assignments
        by_staff_day = Counter((a.staff_id, a.date) for a in result.assignments)
        assert all(c <= 1 for c in by_staff_day.values())

        # Every role filled every day
        by_role_day = Counter((a.role, a.date) for a in result.assignments)
        for r in roles:
            for d in dates:
                assert by_role_day[(r, d)] == 1

    def test_infeasible_insufficient_staff(self):
        """1 staff, 1 role, 7 days, 5 blocked — infeasible."""
        roles = [Role.WARD]
        staff = [StaffMember(id="s0", name="S0", eligible_roles=roles)]
        dates = _make_dates(date(2026, 3, 1), 7)
        requests = [
            DayRequest(
                staff_id="s0",
                date=d,
                request_type=RequestType.BLOCKED if i < 5 else RequestType.AVAILABLE,
            )
            for i, d in enumerate(dates)
        ]

        result = solve_schedule(staff, roles, dates, requests, time_limit_seconds=5)
        assert not result.feasible
        assert "ward" in result.diagnosis.lower() or "infeasible" in result.diagnosis.lower()

    def test_blocked_days_respected(self):
        """Staff blocked on a day should not be assigned."""
        roles = [Role.WARD]
        staff = _make_staff(3, roles)
        dates = _make_dates(date(2026, 3, 1), 3)
        blocked_date = dates[1]

        requests = _available_requests(staff, dates)
        # Block staff 0 on day 2
        requests = [
            r if not (r.staff_id == "s0" and r.date == blocked_date) else
            DayRequest(staff_id="s0", date=blocked_date, request_type=RequestType.BLOCKED)
            for r in requests
        ]

        result = solve_schedule(staff, roles, dates, requests, time_limit_seconds=5)
        assert result.feasible
        blocked_assignments = [a for a in result.assignments if a.staff_id == "s0" and a.date == blocked_date]
        assert len(blocked_assignments) == 0

    def test_no_double_duty(self):
        """No person assigned to two roles on same day."""
        roles = [Role.ONCALL_I, Role.WARD, Role.ICCU]
        staff = _make_staff(5, roles)
        dates = _make_dates(date(2026, 3, 1), 7)
        requests = _available_requests(staff, dates)

        result = solve_schedule(staff, roles, dates, requests, time_limit_seconds=10)
        assert result.feasible
        by_staff_day = Counter((a.staff_id, a.date) for a in result.assignments)
        assert all(c <= 1 for c in by_staff_day.values())


class TestSoftConstraints:
    def test_fairness_balanced_distribution(self):
        """4 staff, 1 role, 28 days — each should get 7 ± 1 shifts."""
        roles = [Role.ONCALL_I]
        staff = _make_staff(4, roles)
        dates = _make_dates(date(2026, 3, 1), 28)
        requests = _available_requests(staff, dates)

        result = solve_schedule(staff, roles, dates, requests, time_limit_seconds=10)
        assert result.feasible

        counts = Counter(a.staff_id for a in result.assignments)
        assert all(6 <= c <= 8 for c in counts.values()), f"Unbalanced: {counts}"

    def test_weekend_fairness(self):
        """5 staff, 1 role, 28 days — no one gets 2+ more weekends than another."""
        roles = [Role.ONCALL_I]
        staff = _make_staff(5, roles)
        # 28 days starting Monday March 2
        dates = _make_dates(date(2026, 3, 2), 28)
        requests = _available_requests(staff, dates)

        result = solve_schedule(staff, roles, dates, requests, time_limit_seconds=10)
        assert result.feasible

        weekend_counts = Counter()
        for a in result.assignments:
            if a.date.weekday() in (4, 5):
                weekend_counts[a.staff_id] += 1

        if weekend_counts:
            max_wknd = max(weekend_counts.values())
            min_wknd = min(weekend_counts.get(s.id, 0) for s in staff)
            assert max_wknd - min_wknd <= 2, f"Weekend imbalance: {dict(weekend_counts)}"

    def test_preference_respected(self):
        """When two staff are equivalent, prefer the one who marked preferred."""
        roles = [Role.WARD]
        staff = _make_staff(2, roles)
        target_date = date(2026, 3, 5)
        dates = [target_date]

        requests = [
            DayRequest(staff_id="s0", date=target_date, request_type=RequestType.NOT_PREFERRED),
            DayRequest(staff_id="s1", date=target_date, request_type=RequestType.PREFERRED),
        ]

        result = solve_schedule(staff, roles, dates, requests, time_limit_seconds=5)
        assert result.feasible
        assert result.assignments[0].staff_id == "s1"

    def test_consecutive_days_limit(self):
        """Staff with max_consecutive_days=3 should not have 4+ in a row."""
        roles = [Role.WARD]
        staff = [
            StaffMember(id="s0", name="S0", eligible_roles=roles, max_consecutive_days=3),
            StaffMember(id="s1", name="S1", eligible_roles=roles, max_consecutive_days=3),
        ]
        dates = _make_dates(date(2026, 3, 1), 14)
        requests = _available_requests(staff, dates)

        result = solve_schedule(staff, roles, dates, requests, time_limit_seconds=10)
        assert result.feasible

        for s in staff:
            assigned_dates = sorted(a.date for a in result.assignments if a.staff_id == s.id)
            max_streak = _max_consecutive(assigned_dates)
            assert max_streak <= 3, f"{s.id} has streak of {max_streak}"

    def test_solver_time_limit(self):
        """Solver should return within roughly the time limit."""
        roles = [Role.WARD]
        staff = _make_staff(3, roles)
        dates = _make_dates(date(2026, 3, 1), 7)
        requests = _available_requests(staff, dates)

        result = solve_schedule(staff, roles, dates, requests, time_limit_seconds=5)
        assert result.solve_time_seconds < 10  # generous upper bound


def _max_consecutive(sorted_dates: list[date]) -> int:
    if not sorted_dates:
        return 0
    max_streak = 1
    current = 1
    for i in range(1, len(sorted_dates)):
        if (sorted_dates[i] - sorted_dates[i - 1]).days == 1:
            current += 1
            max_streak = max(max_streak, current)
        else:
            current = 1
    return max_streak
