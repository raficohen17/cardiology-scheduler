"""Data models for the shift scheduler."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class Role(str, Enum):
    """Rotation roles in the cardiology department."""

    CATHETERIZATION = "catheterization"
    WARD = "ward"
    ICCU = "iccu"
    ONCALL_I = "oncall_i"
    HALF_ONCALL = "half_oncall"
    ONCALL_II = "oncall_ii"
    INTERIM_VISIT = "interim_visit"
    INTERIM_STANDBY = "interim_standby"

    @property
    def hebrew_name(self) -> str:
        return _HEBREW_NAMES[self]


_HEBREW_NAMES: dict[Role, str] = {
    Role.CATHETERIZATION: "צנתורים",
    Role.WARD: "מערך",
    Role.ICCU: "ICCU",
    Role.ONCALL_I: "תורן I",
    Role.HALF_ONCALL: "חצי תורן",
    Role.ONCALL_II: "תורן II",
    Role.INTERIM_VISIT: "ביקור ביניים",
    Role.INTERIM_STANDBY: "כונן ביניים",
}


class RequestType(str, Enum):
    """Type of availability request for a given day."""

    AVAILABLE = "available"
    BLOCKED = "blocked"
    VACATION = "vacation"
    CONFERENCE = "conference"
    PREFERRED = "preferred"
    NOT_PREFERRED = "not_preferred"


@dataclass
class StaffMember:
    """A physician in the department roster."""

    id: str
    name: str
    eligible_roles: list[Role]
    max_shifts_per_week: int = 5
    max_consecutive_days: int = 3


@dataclass
class DayRequest:
    """A single staff member's availability for a single day."""

    staff_id: str
    date: date
    request_type: RequestType = RequestType.AVAILABLE
    preferred: bool = False
    notes: str = ""


@dataclass
class ScheduleAssignment:
    """A single assignment: one person, one role, one day."""

    staff_id: str
    date: date
    role: Role


@dataclass
class SolverResult:
    """Result from the CP-SAT solver."""

    feasible: bool
    assignments: list[ScheduleAssignment] = field(default_factory=list)
    diagnosis: str = ""
    solve_time_seconds: float = 0.0
