"""Generate realistic test data for March 2026 with 24 physicians."""

import random
from collections import defaultdict
from datetime import date

from openpyxl import Workbook

from shift_scheduler.config import load_staff_config
from shift_scheduler.models import Role, RequestType
from shift_scheduler.template import COLUMNS

random.seed(42)

MONTH_YEAR = (2026, 3)
NUM_DAYS = 31
STAFF_CONFIG = "staff_config.yaml"
OUTPUT = "requests_march2026.xlsx"

HEBREW_NOTES = [
    "כנס קרדיולוגיה",
    "חופש משפחתי",
    "השתלמות",
    "יום הולדת",
    "לא זמין בבוקר",
    "מעדיף תורן לילה",
    "חג",
]


def main():
    staff = load_staff_config(STAFF_CONFIG)
    dates = [date(MONTH_YEAR[0], MONTH_YEAR[1], d) for d in range(1, NUM_DAYS + 1)]

    # Build role -> eligible staff index
    role_eligible: dict[Role, list[int]] = defaultdict(list)
    for i, member in enumerate(staff):
        for role in member.eligible_roles:
            role_eligible[role].append(i)

    # Generate unavailability for each staff member, ensuring coverage
    # unavailable[staff_idx] = set of day numbers that are unavailable
    unavailable: dict[int, set[int]] = {i: set() for i in range(len(staff))}

    for i, member in enumerate(staff):
        total_unavailable = random.randint(5, 10)
        vacation_length = 5

        # Try vacation placements that don't break coverage
        for _attempt in range(50):
            vacation_start = random.randint(1, NUM_DAYS - vacation_length + 1)
            vacation_days = set(range(vacation_start, vacation_start + vacation_length))

            if _is_safe_to_block(i, vacation_days, unavailable, staff, role_eligible):
                break
        else:
            # Fallback: shorter vacation
            vacation_days = set()
            for d in range(1, NUM_DAYS + 1):
                if len(vacation_days) >= vacation_length:
                    break
                if _is_safe_to_block(i, {d}, unavailable, staff, role_eligible):
                    vacation_days.add(d)

        unavailable[i] |= vacation_days

        # Scattered blocked days
        remaining = total_unavailable - len(vacation_days)
        candidate_days = [d for d in range(1, NUM_DAYS + 1) if d not in unavailable[i]]
        random.shuffle(candidate_days)
        for d in candidate_days:
            if remaining <= 0:
                break
            if _is_safe_to_block(i, {d}, unavailable, staff, role_eligible):
                unavailable[i].add(d)
                remaining -= 1

    # Write Excel
    wb = Workbook()
    ws = wb.active
    ws.title = f"Requests {MONTH_YEAR[0]}-{MONTH_YEAR[1]:02d}"

    for col, header in enumerate(COLUMNS, 1):
        ws.cell(row=1, column=col, value=header)

    row = 2
    for i, member in enumerate(staff):
        available_days = [d for d in range(1, NUM_DAYS + 1) if d not in unavailable[i]]
        num_preferred = random.randint(0, min(3, len(available_days)))
        preferred_days = set(random.sample(available_days, num_preferred))

        remaining_available = [d for d in available_days if d not in preferred_days]
        num_not_preferred = random.randint(0, min(2, len(remaining_available)))
        not_preferred_days = set(random.sample(remaining_available, num_not_preferred))

        # Find vacation start for notes
        sorted_unavail = sorted(unavailable[i])
        vacation_start = None
        for j in range(len(sorted_unavail) - 4):
            if all(sorted_unavail[j + k] == sorted_unavail[j] + k for k in range(5)):
                vacation_start = sorted_unavail[j]
                break
        vacation_days = set(range(vacation_start, vacation_start + 5)) if vacation_start else set()

        for d in dates:
            day_num = d.day

            if day_num in vacation_days:
                status = "vacation"
                preferred = "no"
                note = "חופש" if day_num == vacation_start else ""
            elif day_num in unavailable[i]:
                status = "blocked"
                preferred = "no"
                note = random.choice(HEBREW_NOTES) if random.random() < 0.3 else ""
            elif day_num in preferred_days:
                status = "available"
                preferred = "yes"
                note = ""
            elif day_num in not_preferred_days:
                status = "not_preferred"
                preferred = "no"
                note = random.choice(["לא מעדיף", ""]) if random.random() < 0.5 else ""
            else:
                status = "available"
                preferred = "no"
                note = ""

            ws.cell(row=row, column=1, value=member.id)
            ws.cell(row=row, column=2, value=member.name)
            ws.cell(row=row, column=3, value=d.isoformat())
            ws.cell(row=row, column=4, value=d.strftime("%A"))
            ws.cell(row=row, column=5, value=status)
            ws.cell(row=row, column=6, value=preferred)
            ws.cell(row=row, column=7, value=note)
            row += 1

    wb.save(OUTPUT)
    print(f"Generated {OUTPUT} with {row - 2} request rows for {len(staff)} staff")

    for i, member in enumerate(staff):
        print(f"  {member.id}: {len(unavailable[i])} unavailable days")


def _is_safe_to_block(
    staff_idx: int,
    days_to_block: set[int],
    unavailable: dict[int, set[int]],
    staff: list,
    role_eligible: dict,
) -> bool:
    """Check if blocking these days for this staff member still leaves >= 2 available per role-day."""
    for role in staff[staff_idx].eligible_roles:
        for day in days_to_block:
            available_count = 0
            for other_idx in role_eligible[role]:
                if other_idx == staff_idx:
                    continue
                if day not in unavailable[other_idx]:
                    available_count += 1
            if available_count < 1:  # need at least 1 other available
                return False
    return True


if __name__ == "__main__":
    main()
