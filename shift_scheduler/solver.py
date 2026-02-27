"""CP-SAT constraint solver for schedule generation."""

from __future__ import annotations

import time
from datetime import date

from ortools.sat.python import cp_model

from shift_scheduler.models import (
    DayRequest,
    RequestType,
    Role,
    ScheduleAssignment,
    SolverResult,
    StaffMember,
)

# Request types that block assignment
_BLOCKED_TYPES = {RequestType.BLOCKED, RequestType.VACATION, RequestType.CONFERENCE}

# Roles excluded from fairness calculations (bonus assignments, not real burden)
_FAIRNESS_EXCLUDED_ROLES = {Role.INTERIM_STANDBY}

# Soft constraint weights
WEIGHT_GLOBAL_FAIRNESS = 500
WEIGHT_FAIRNESS = 50
WEIGHT_WEEKEND = 80
WEIGHT_PREFERENCE = 10
WEIGHT_CONSECUTIVE = 5


def solve_schedule(
    staff: list[StaffMember],
    roles: list[Role],
    dates: list[date],
    requests: list[DayRequest],
    time_limit_seconds: int = 30,
) -> SolverResult:
    """Generate an optimal schedule using CP-SAT.

    Hard constraints:
      - Every role filled every day by exactly one eligible person
      - No person assigned to more than one role per day
      - Blocked/vacation/conference days respected

    Soft constraints (objective):
      - Fairness: minimize max-min shift difference per role
      - Weekend fairness: balance Friday/Saturday assignments
      - Preferences: favor preferred days, avoid not_preferred
      - Consecutive: minimize consecutive assigned days
    """
    start_time = time.monotonic()

    model = cp_model.CpModel()

    # Index helpers
    staff_by_id = {s.id: s for s in staff}
    request_map = _build_request_map(requests)
    eligible = _build_eligibility(staff, roles)

    # Decision variables: assignment[staff_id][date][role] = BoolVar
    assignment: dict[str, dict[date, dict[Role, cp_model.IntVar]]] = {}
    for s in staff:
        assignment[s.id] = {}
        for d in dates:
            assignment[s.id][d] = {}
            for r in roles:
                var_name = f"assign_{s.id}_{d.isoformat()}_{r.value}"
                assignment[s.id][d][r] = model.new_bool_var(var_name)

    # --- Hard constraints ---

    # 1. Role coverage: exactly one person per role per day
    for d in dates:
        for r in roles:
            eligible_vars = [
                assignment[s.id][d][r]
                for s in staff
                if r in eligible[s.id]
            ]
            if not eligible_vars:
                return SolverResult(
                    feasible=False,
                    diagnosis=f"No eligible staff for role {r.value} on {d.isoformat()}",
                    solve_time_seconds=time.monotonic() - start_time,
                )
            model.add(sum(eligible_vars) == 1)

    # 2. Eligibility: can't assign to non-eligible roles
    for s in staff:
        for d in dates:
            for r in roles:
                if r not in eligible[s.id]:
                    model.add(assignment[s.id][d][r] == 0)

    # 3. No double duty: at most one role per day per person
    for s in staff:
        for d in dates:
            model.add(sum(assignment[s.id][d][r] for r in roles) <= 1)

    # 4. Blocked days: no assignment on blocked/vacation/conference days
    for s in staff:
        for d in dates:
            req_type = request_map.get((s.id, d), RequestType.AVAILABLE)
            if req_type in _BLOCKED_TYPES:
                for r in roles:
                    model.add(assignment[s.id][d][r] == 0)

    # 5. Max consecutive days
    for s in staff:
        max_consec = staff_by_id[s.id].max_consecutive_days
        for i in range(len(dates) - max_consec):
            window = dates[i : i + max_consec + 1]
            total_in_window = sum(
                assignment[s.id][d][r] for d in window for r in roles
            )
            model.add(total_in_window <= max_consec)

    # --- Soft constraints (objective) ---
    objective_terms: list[cp_model.LinearExpr] = []

    # Global fairness: minimize max total shifts across all staff
    _add_global_fairness(model, assignment, staff, roles, dates, objective_terms)

    # Per-role fairness: minimize max-min shift count per role
    _add_fairness_objective(model, assignment, staff, roles, dates, eligible, objective_terms)

    # Weekend fairness
    _add_weekend_fairness(model, assignment, staff, roles, dates, eligible, objective_terms)

    # Preference respect
    _add_preference_objective(model, assignment, staff, roles, dates, request_map, objective_terms)

    # Consecutive day penalty
    _add_consecutive_penalty(model, assignment, staff, roles, dates, objective_terms)

    if objective_terms:
        model.minimize(sum(objective_terms))

    # Solve
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_seconds
    status = solver.solve(model)

    solve_time = time.monotonic() - start_time

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        assignments = _extract_assignments(solver, assignment, staff, roles, dates)
        return SolverResult(
            feasible=True,
            assignments=assignments,
            solve_time_seconds=solve_time,
        )

    return SolverResult(
        feasible=False,
        diagnosis=_diagnose_infeasibility(staff, roles, dates, request_map, eligible),
        solve_time_seconds=solve_time,
    )


def _build_request_map(
    requests: list[DayRequest],
) -> dict[tuple[str, date], RequestType]:
    return {(r.staff_id, r.date): r.request_type for r in requests}


def _build_eligibility(
    staff: list[StaffMember], roles: list[Role]
) -> dict[str, set[Role]]:
    return {s.id: set(s.eligible_roles) & set(roles) for s in staff}


def _add_global_fairness(model, assignment, staff, roles, dates, terms):
    """Minimize the max total shifts across all staff (global load balancing).

    Two components:
    1. Minimize the global max (strongest: prevents piling shifts on anyone)
    2. Minimize max-min difference across all staff
    """
    burden_roles = [r for r in roles if r not in _FAIRNESS_EXCLUDED_ROLES]
    total_counts = []
    for s in staff:
        total = model.new_int_var(0, len(dates) * len(burden_roles), f"total_{s.id}")
        model.add(total == sum(assignment[s.id][d][r] for d in dates for r in burden_roles))
        total_counts.append(total)

    # Minimize the max (push the ceiling down as hard as possible)
    global_max = model.new_int_var(0, len(dates) * len(burden_roles), "global_max")
    model.add_max_equality(global_max, total_counts)
    terms.append(global_max * WEIGHT_GLOBAL_FAIRNESS)

    # Also minimize max-min spread
    global_min = model.new_int_var(0, len(dates) * len(burden_roles), "global_min")
    model.add_min_equality(global_min, total_counts)
    global_diff = model.new_int_var(0, len(dates) * len(burden_roles), "global_diff")
    model.add(global_diff == global_max - global_min)
    terms.append(global_diff * WEIGHT_GLOBAL_FAIRNESS)


def _add_fairness_objective(model, assignment, staff, roles, dates, eligible, terms):
    """Minimize the max-min shift count difference per role."""
    for r in roles:
        if r in _FAIRNESS_EXCLUDED_ROLES:
            continue
        eligible_staff = [s for s in staff if r in eligible[s.id]]
        if len(eligible_staff) < 2:
            continue
        shift_counts = []
        for s in eligible_staff:
            count = model.new_int_var(0, len(dates), f"count_{s.id}_{r.value}")
            model.add(count == sum(assignment[s.id][d][r] for d in dates))
            shift_counts.append(count)

        max_count = model.new_int_var(0, len(dates), f"max_{r.value}")
        min_count = model.new_int_var(0, len(dates), f"min_{r.value}")
        model.add_max_equality(max_count, shift_counts)
        model.add_min_equality(min_count, shift_counts)

        diff = model.new_int_var(0, len(dates), f"diff_{r.value}")
        model.add(diff == max_count - min_count)
        terms.append(diff * WEIGHT_FAIRNESS)


def _add_weekend_fairness(model, assignment, staff, roles, dates, eligible, terms):
    """Balance Friday/Saturday assignments among eligible staff."""
    weekend_dates = [d for d in dates if d.weekday() in (4, 5)]
    if not weekend_dates:
        return

    for r in roles:
        if r in _FAIRNESS_EXCLUDED_ROLES:
            continue
        eligible_staff = [s for s in staff if r in eligible[s.id]]
        if len(eligible_staff) < 2:
            continue

        weekend_counts = []
        for s in eligible_staff:
            count = model.new_int_var(0, len(weekend_dates), f"wknd_{s.id}_{r.value}")
            model.add(count == sum(assignment[s.id][d][r] for d in weekend_dates))
            weekend_counts.append(count)

        max_wknd = model.new_int_var(0, len(weekend_dates), f"max_wknd_{r.value}")
        min_wknd = model.new_int_var(0, len(weekend_dates), f"min_wknd_{r.value}")
        model.add_max_equality(max_wknd, weekend_counts)
        model.add_min_equality(min_wknd, weekend_counts)

        diff = model.new_int_var(0, len(weekend_dates), f"wknd_diff_{r.value}")
        model.add(diff == max_wknd - min_wknd)
        terms.append(diff * WEIGHT_WEEKEND)


def _add_preference_objective(model, assignment, staff, roles, dates, request_map, terms):
    """Penalty for assigning on not_preferred, bonus for preferred."""
    for s in staff:
        for d in dates:
            req_type = request_map.get((s.id, d), RequestType.AVAILABLE)
            for r in roles:
                if req_type == RequestType.NOT_PREFERRED:
                    terms.append(assignment[s.id][d][r] * WEIGHT_PREFERENCE)
                elif req_type == RequestType.PREFERRED:
                    terms.append(assignment[s.id][d][r] * (-WEIGHT_PREFERENCE))


def _add_consecutive_penalty(model, assignment, staff, roles, dates, terms):
    """Small penalty for pairs of consecutive assigned days."""
    for s in staff:
        for i in range(len(dates) - 1):
            d1, d2 = dates[i], dates[i + 1]
            for r in roles:
                # Both assigned on consecutive days: penalty
                pair = model.new_bool_var(f"consec_{s.id}_{d1}_{r.value}")
                assigned_d1 = sum(assignment[s.id][d1][r2] for r2 in roles)
                assigned_d2 = sum(assignment[s.id][d2][r2] for r2 in roles)
                # pair == 1 only if both days assigned
                model.add(assigned_d1 + assigned_d2 - 1 <= pair)
                model.add(pair <= assigned_d1)
                model.add(pair <= assigned_d2)
                terms.append(pair * WEIGHT_CONSECUTIVE)
                break  # only one pair variable per staff-day pair


def _extract_assignments(solver, assignment, staff, roles, dates):
    result = []
    for s in staff:
        for d in dates:
            for r in roles:
                if solver.value(assignment[s.id][d][r]):
                    result.append(ScheduleAssignment(staff_id=s.id, date=d, role=r))
    return result


def _diagnose_infeasibility(staff, roles, dates, request_map, eligible):
    """Try to identify which role/day combinations are problematic."""
    issues = []
    for d in dates:
        for r in roles:
            available_count = sum(
                1
                for s in staff
                if r in eligible[s.id]
                and request_map.get((s.id, d), RequestType.AVAILABLE) not in _BLOCKED_TYPES
            )
            if available_count == 0:
                issues.append(f"No available staff for {r.value} on {d.isoformat()}")
    if issues:
        return "Infeasible schedule:\n" + "\n".join(issues)
    return "Schedule is infeasible but root cause could not be pinpointed. Try relaxing constraints."
