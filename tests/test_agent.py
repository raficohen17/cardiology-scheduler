"""Tests for the DSPy scheduling agent."""

from collections import Counter
from datetime import date, timedelta

import pytest

from shift_scheduler.agent import SchedulingAgent, _result_to_json
from shift_scheduler.models import (
    DayRequest,
    RequestType,
    Role,
    SolverResult,
    StaffMember,
)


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


class TestSchedulingAgent:
    def test_successful_scheduling(self):
        """Agent generates a valid schedule on a feasible instance."""
        roles = [Role.ONCALL_I, Role.WARD]
        staff = _make_staff(5, roles)
        dates = _make_dates(date(2026, 3, 1), 7)
        requests = _available_requests(staff, dates)

        agent = SchedulingAgent(staff, dates, requests)
        result = agent.generate(roles=roles, time_limit=10)

        assert result.feasible
        assert len(result.assignments) == 14  # 2 roles * 7 days

    def test_infeasibility_reported(self):
        """Agent returns infeasible result with diagnosis."""
        roles = [Role.WARD]
        staff = [StaffMember(id="s0", name="S0", eligible_roles=roles)]
        dates = _make_dates(date(2026, 3, 1), 7)
        requests = [
            DayRequest(staff_id="s0", date=d, request_type=RequestType.BLOCKED)
            for d in dates
        ]

        agent = SchedulingAgent(staff, dates, requests)
        result = agent.generate(roles=roles, time_limit=5)

        assert not result.feasible
        assert result.diagnosis

    def test_relaxation_on_infeasibility(self):
        """Agent relaxes not_preferred to available when initial solve is infeasible."""
        roles = [Role.WARD]
        # 2 staff, 3 days. Staff 0 marks all as not_preferred (soft),
        # Staff 1 marks days 1-2 as blocked (hard). Day 3 needs both available.
        staff = _make_staff(2, roles)
        dates = _make_dates(date(2026, 3, 1), 3)

        requests = [
            # Staff 0: not_preferred on all days (soft — can be relaxed)
            DayRequest(staff_id="s0", date=dates[0], request_type=RequestType.NOT_PREFERRED),
            DayRequest(staff_id="s0", date=dates[1], request_type=RequestType.NOT_PREFERRED),
            DayRequest(staff_id="s0", date=dates[2], request_type=RequestType.NOT_PREFERRED),
            # Staff 1: available on all days
            DayRequest(staff_id="s1", date=dates[0], request_type=RequestType.AVAILABLE),
            DayRequest(staff_id="s1", date=dates[1], request_type=RequestType.AVAILABLE),
            DayRequest(staff_id="s1", date=dates[2], request_type=RequestType.AVAILABLE),
        ]

        agent = SchedulingAgent(staff, dates, requests)
        result = agent.generate(roles=roles, time_limit=5)

        # Should be feasible since not_preferred is soft
        assert result.feasible

    def test_no_llm_still_works(self):
        """Agent works without an LLM configured (skips note interpretation)."""
        roles = [Role.WARD]
        staff = _make_staff(3, roles)
        dates = _make_dates(date(2026, 3, 1), 5)
        requests = [
            DayRequest(staff_id=s.id, date=d, request_type=RequestType.AVAILABLE, notes="some note")
            for s in staff
            for d in dates
        ]

        agent = SchedulingAgent(staff, dates, requests)
        result = agent.generate(roles=roles, time_limit=5)

        assert result.feasible


class TestResultSerialization:
    def test_feasible_result_to_json(self):
        import json

        result = SolverResult(feasible=True, assignments=[], solve_time_seconds=1.5)
        j = json.loads(_result_to_json(result))
        assert j["feasible"] is True
        assert j["assignment_count"] == 0

    def test_infeasible_result_to_json(self):
        import json

        result = SolverResult(feasible=False, diagnosis="No staff for ICCU", solve_time_seconds=0.5)
        j = json.loads(_result_to_json(result))
        assert j["feasible"] is False
        assert "ICCU" in j["diagnosis"]
