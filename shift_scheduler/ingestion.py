"""Excel request ingestion."""

from __future__ import annotations

import calendar
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

from shift_scheduler.models import DayRequest, RequestType, StaffMember


class IngestionError(Exception):
    """Raised when a request file is invalid."""


VALID_STATUSES = {rt.value for rt in RequestType}


def parse_requests(
    path: str | Path,
    staff: list[StaffMember],
    year: int,
    month: int,
) -> list[DayRequest]:
    """Parse a request Excel template into a list of DayRequest objects."""
    path = Path(path)
    wb = load_workbook(path, data_only=True)
    ws = wb.active

    staff_ids = {s.id for s in staff}
    num_days = calendar.monthrange(year, month)[1]
    first_day = date(year, month, 1)
    last_day = date(year, month, num_days)

    errors: list[str] = []
    requests: list[DayRequest] = []
    seen_staff: set[str] = set()

    for row_idx in range(2, ws.max_row + 1):
        staff_id = ws.cell(row=row_idx, column=1).value
        if staff_id is None:
            continue

        staff_id = str(staff_id).strip()

        # Validate staff_id
        if staff_id not in staff_ids:
            errors.append(f"Row {row_idx}: unknown staff_id '{staff_id}'")
            continue

        seen_staff.add(staff_id)

        # Parse date
        date_val = ws.cell(row=row_idx, column=3).value
        try:
            if isinstance(date_val, str):
                d = date.fromisoformat(date_val)
            elif hasattr(date_val, "date"):
                d = date_val.date()
            else:
                d = date_val
        except (ValueError, TypeError):
            errors.append(f"Row {row_idx}: invalid date '{date_val}'")
            continue

        if d < first_day or d > last_day:
            errors.append(
                f"Row {row_idx}: date {d.isoformat()} is outside target month {year}-{month:02d}"
            )
            continue

        # Parse status
        status_val = str(ws.cell(row=row_idx, column=5).value or "available").strip().lower()
        if status_val not in VALID_STATUSES:
            errors.append(
                f"Row {row_idx}: invalid status '{status_val}'. "
                f"Valid values: {sorted(VALID_STATUSES)}"
            )
            continue

        # Parse preferred
        preferred_val = str(ws.cell(row=row_idx, column=6).value or "no").strip().lower()
        preferred = preferred_val in ("yes", "true", "1")

        # Parse notes
        notes = str(ws.cell(row=row_idx, column=7).value or "").strip()

        requests.append(
            DayRequest(
                staff_id=staff_id,
                date=d,
                request_type=RequestType(status_val),
                preferred=preferred,
                notes=notes,
            )
        )

    if errors:
        raise IngestionError(
            f"Request file has {len(errors)} error(s):\n" + "\n".join(errors)
        )

    # Default missing staff to available for all days
    requests.extend(_default_missing_staff(staff, seen_staff, year, month))

    return requests


def _default_missing_staff(
    staff: list[StaffMember],
    seen_staff: set[str],
    year: int,
    month: int,
) -> list[DayRequest]:
    """Create default 'available' requests for staff with no rows."""
    num_days = calendar.monthrange(year, month)[1]
    defaults: list[DayRequest] = []
    for member in staff:
        if member.id not in seen_staff:
            for day in range(1, num_days + 1):
                defaults.append(
                    DayRequest(
                        staff_id=member.id,
                        date=date(year, month, day),
                        request_type=RequestType.AVAILABLE,
                    )
                )
    return defaults
