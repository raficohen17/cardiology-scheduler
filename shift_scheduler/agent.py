"""DSPy RLM agent for schedule orchestration."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import dspy

from shift_scheduler.models import (
    DayRequest,
    RequestType,
    Role,
    ScheduleAssignment,
    SolverResult,
    StaffMember,
)
from shift_scheduler.solver import solve_schedule


def _make_solver_fn(
    staff: list[StaffMember], dates: list[date], requests: list[DayRequest]
):
    """Create a solver function that can be called from the RLM sandbox."""

    def schedule_solver(
        role_names: list[str] | None = None,
        time_limit: int = 30,
    ) -> dict:
        """Solve a shift scheduling problem using CP-SAT constraint solver.

        Args:
            role_names: List of role names to schedule (e.g., ["ward", "iccu"]).
                       If None, schedules all 9 roles.
            time_limit: Solver time limit in seconds.

        Returns:
            Dict with 'feasible' (bool), 'assignments' (list of dicts) or 'diagnosis' (str),
            and 'solve_time_seconds'.
        """
        if role_names is None:
            roles = list(Role)
        else:
            roles = [Role(name) for name in role_names]

        result = solve_schedule(staff, roles, dates, requests, time_limit_seconds=time_limit)
        return _result_to_dict(result)

    return schedule_solver


def _make_interpret_fn():
    """Create a note interpretation function for the RLM sandbox."""

    def interpret_note(note_text: str) -> dict:
        """Interpret a Hebrew/English scheduling note into a structured constraint.

        Args:
            note_text: The free-text note to interpret.

        Returns:
            Dict with 'request_type' (str) and 'reasoning' (str).
        """
        interpreter = dspy.Predict("note: str -> request_type: str, reasoning: str")
        result = interpreter(
            note=f"Interpret this scheduling note into a constraint type. "
            f"Valid types: available, blocked, vacation, conference, preferred, not_preferred. "
            f"Note: '{note_text}'"
        )
        req_type = result.request_type.strip().lower()
        valid = {rt.value for rt in RequestType}
        if req_type not in valid:
            req_type = "blocked"
        return {"request_type": req_type, "reasoning": result.reasoning}

    return interpret_note


class SchedulingAgent:
    """DSPy RLM-based agent that orchestrates schedule generation.

    The RLM writes Python code in a sandboxed REPL to:
    1. Analyze staff requests and constraints
    2. Call the solver tool
    3. Inspect results and handle infeasibility
    4. Interpret ambiguous Hebrew notes via sub-LLM calls
    """

    def __init__(self, staff: list[StaffMember], dates: list[date], requests: list[DayRequest]):
        self.staff = staff
        self.dates = dates
        self.requests = requests

    def generate(
        self,
        roles: list[Role] | None = None,
        time_limit: int = 30,
        max_retries: int = 2,
    ) -> SolverResult:
        """Run the agent to generate a schedule.

        If an LLM is configured, uses dspy.RLM for intelligent orchestration.
        Otherwise, falls back to direct solver invocation.
        """
        try:
            lm = dspy.settings.lm
        except Exception:
            lm = None

        if lm is not None:
            return self._generate_with_rlm(roles, time_limit)

        return self._generate_direct(roles, time_limit, max_retries)

    def _generate_with_rlm(
        self,
        roles: list[Role] | None,
        time_limit: int,
    ) -> SolverResult:
        """Use dspy.RLM to orchestrate schedule generation."""
        solver_fn = _make_solver_fn(self.staff, self.dates, self.requests)
        interpret_fn = _make_interpret_fn()

        rlm = dspy.RLM(
            "staff_summary, request_summary, instructions -> schedule_json: str",
            max_iterations=10,
            tools=[solver_fn, interpret_fn],
        )

        staff_summary = _summarize_staff(self.staff)
        request_summary = _summarize_requests(self.requests)

        role_names = [r.value for r in (roles or list(Role))]
        instructions = (
            f"Generate a monthly shift schedule. "
            f"Roles to schedule: {role_names}. "
            f"Time limit: {time_limit}s. "
            f"Call schedule_solver() to generate the schedule. "
            f"If any requests have ambiguous notes, call interpret_note() first. "
            f"If infeasible, analyze the diagnosis and try again with a subset of roles. "
            f"Return the solver result as a JSON string."
        )

        result = rlm(
            staff_summary=staff_summary,
            request_summary=request_summary,
            instructions=instructions,
        )

        # Parse RLM output back into SolverResult
        try:
            data = json.loads(result.schedule_json)
            return _dict_to_result(data)
        except (json.JSONDecodeError, KeyError):
            # Fallback: direct solve
            return self._generate_direct(roles, time_limit, max_retries=2)

    def _generate_direct(
        self,
        roles: list[Role] | None,
        time_limit: int,
        max_retries: int,
    ) -> SolverResult:
        """Direct solver invocation without LLM orchestration."""
        self._interpret_ambiguous_notes()

        if roles is None:
            roles = list(Role)

        result = solve_schedule(
            self.staff, roles, self.dates, self.requests,
            time_limit_seconds=time_limit,
        )

        if result.feasible:
            return result

        for attempt in range(max_retries):
            relaxed_requests = self._relax_constraints(attempt + 1)
            result = solve_schedule(
                self.staff, roles, self.dates, relaxed_requests,
                time_limit_seconds=time_limit,
            )
            if result.feasible:
                result.diagnosis = f"Schedule found after relaxing constraints (attempt {attempt + 2})"
                return result

        return result

    def _interpret_ambiguous_notes(self) -> None:
        """Use LLM to interpret notes (only if LLM configured)."""
        try:
            lm = dspy.settings.lm
        except Exception:
            lm = None

        if lm is None:
            return

        interpret_fn = _make_interpret_fn()
        for req in self.requests:
            if req.notes and req.request_type == RequestType.AVAILABLE:
                try:
                    parsed = interpret_fn(req.notes)
                    req.request_type = RequestType(parsed["request_type"])
                except Exception:
                    pass

    def _relax_constraints(self, attempt: int) -> list[DayRequest]:
        """Convert not_preferred to available for retry."""
        relaxed = []
        for req in self.requests:
            if attempt >= 1 and req.request_type == RequestType.NOT_PREFERRED:
                relaxed.append(DayRequest(
                    staff_id=req.staff_id,
                    date=req.date,
                    request_type=RequestType.AVAILABLE,
                    preferred=False,
                    notes=req.notes,
                ))
            else:
                relaxed.append(req)
        return relaxed


def _summarize_staff(staff: list[StaffMember]) -> str:
    lines = [f"{len(staff)} staff members:"]
    for s in staff:
        roles = ", ".join(r.value for r in s.eligible_roles)
        lines.append(f"  {s.id} ({s.name}): roles=[{roles}], max_consec={s.max_consecutive_days}")
    return "\n".join(lines)


def _summarize_requests(requests: list[DayRequest]) -> str:
    from collections import Counter
    type_counts = Counter(r.request_type.value for r in requests)
    notes_count = sum(1 for r in requests if r.notes)
    lines = [
        f"{len(requests)} total request entries",
        f"By type: {dict(type_counts)}",
        f"Entries with notes: {notes_count}",
    ]
    return "\n".join(lines)


def _result_to_dict(result: SolverResult) -> dict[str, Any]:
    data: dict[str, Any] = {
        "feasible": result.feasible,
        "solve_time_seconds": result.solve_time_seconds,
    }
    if result.feasible:
        data["assignments"] = [
            {"staff_id": a.staff_id, "date": a.date.isoformat(), "role": a.role.value}
            for a in result.assignments
        ]
        data["assignment_count"] = len(result.assignments)
    else:
        data["diagnosis"] = result.diagnosis
    return data


def _result_to_json(result: SolverResult) -> str:
    return json.dumps(_result_to_dict(result))


def _dict_to_result(data: dict) -> SolverResult:
    if data.get("feasible"):
        assignments = [
            ScheduleAssignment(
                staff_id=a["staff_id"],
                date=date.fromisoformat(a["date"]),
                role=Role(a["role"]),
            )
            for a in data.get("assignments", [])
        ]
        return SolverResult(
            feasible=True,
            assignments=assignments,
            solve_time_seconds=data.get("solve_time_seconds", 0),
        )
    return SolverResult(
        feasible=False,
        diagnosis=data.get("diagnosis", "Unknown"),
        solve_time_seconds=data.get("solve_time_seconds", 0),
    )
