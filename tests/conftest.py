"""Shared test fixtures for shift scheduler tests."""

from datetime import date

import pytest

from shift_scheduler.models import (
    DayRequest,
    RequestType,
    Role,
    StaffMember,
)


@pytest.fixture
def sample_staff():
    """A small roster of 5 staff for unit tests."""
    return [
        StaffMember(
            id="doc_a",
            name="דוקטור א",
            eligible_roles=[Role.ONCALL_I, Role.ICCU],
        ),
        StaffMember(
            id="doc_b",
            name="דוקטור ב",
            eligible_roles=[Role.ONCALL_I, Role.WARD],
        ),
        StaffMember(
            id="doc_c",
            name="דוקטור ג",
            eligible_roles=[Role.ICCU, Role.WARD],
        ),
        StaffMember(
            id="doc_d",
            name="דוקטור ד",
            eligible_roles=[Role.ONCALL_I, Role.ICCU],
        ),
        StaffMember(
            id="doc_e",
            name="דוקטור ה",
            eligible_roles=[Role.WARD, Role.ONCALL_I],
        ),
    ]


@pytest.fixture
def march_2026_dates():
    """All dates in March 2026."""
    return [date(2026, 3, d) for d in range(1, 32)]


@pytest.fixture
def all_available_requests(sample_staff, march_2026_dates):
    """Requests where everyone is available every day."""
    return [
        DayRequest(staff_id=s.id, date=d, request_type=RequestType.AVAILABLE)
        for s in sample_staff
        for d in march_2026_dates
    ]
