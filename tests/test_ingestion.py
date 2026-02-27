"""Tests for request ingestion."""

import pytest
from openpyxl import Workbook

from shift_scheduler.ingestion import IngestionError, parse_requests
from shift_scheduler.models import RequestType, Role, StaffMember


def _make_staff():
    return [
        StaffMember(id="doc_a", name="A", eligible_roles=[Role.WARD]),
        StaffMember(id="doc_b", name="B", eligible_roles=[Role.ICCU]),
    ]


def _write_request_file(path, rows):
    """Write a request Excel file with given data rows (no header)."""
    wb = Workbook()
    ws = wb.active
    headers = ["staff_id", "name", "date", "day_of_week", "status", "preferred", "notes"]
    for col, h in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=h)
    for r_idx, row_data in enumerate(rows, start=2):
        for c_idx, val in enumerate(row_data, start=1):
            ws.cell(row=r_idx, column=c_idx, value=val)
    wb.save(path)


def test_valid_file_parsed(tmp_path):
    staff = _make_staff()
    rows = [
        ("doc_a", "A", "2026-03-01", "Sunday", "available", "no", ""),
        ("doc_a", "A", "2026-03-02", "Monday", "blocked", "no", ""),
        ("doc_b", "B", "2026-03-01", "Sunday", "vacation", "no", "holiday"),
        ("doc_b", "B", "2026-03-02", "Monday", "available", "yes", ""),
    ]
    path = tmp_path / "requests.xlsx"
    _write_request_file(path, rows)

    requests = parse_requests(path, staff, 2026, 3)
    # 4 explicit + 29 defaults for doc_a + 29 defaults for doc_b = 62
    explicit = [r for r in requests if r.date.day <= 2]
    assert len(explicit) == 4
    assert explicit[1].request_type == RequestType.BLOCKED
    assert explicit[2].request_type == RequestType.VACATION
    assert explicit[3].preferred is True


def test_unknown_staff_raises(tmp_path):
    staff = _make_staff()
    rows = [
        ("unknown_person", "X", "2026-03-01", "Sunday", "available", "no", ""),
    ]
    path = tmp_path / "requests.xlsx"
    _write_request_file(path, rows)

    with pytest.raises(IngestionError, match="unknown_person"):
        parse_requests(path, staff, 2026, 3)


def test_invalid_status_raises(tmp_path):
    staff = _make_staff()
    rows = [
        ("doc_a", "A", "2026-03-01", "Sunday", "maybe", "no", ""),
    ]
    path = tmp_path / "requests.xlsx"
    _write_request_file(path, rows)

    with pytest.raises(IngestionError, match="maybe"):
        parse_requests(path, staff, 2026, 3)


def test_out_of_range_date_raises(tmp_path):
    staff = _make_staff()
    rows = [
        ("doc_a", "A", "2026-04-01", "Wednesday", "available", "no", ""),
    ]
    path = tmp_path / "requests.xlsx"
    _write_request_file(path, rows)

    with pytest.raises(IngestionError, match="2026-04-01"):
        parse_requests(path, staff, 2026, 3)


def test_missing_staff_gets_defaults(tmp_path):
    staff = [
        StaffMember(id="doc_a", name="A", eligible_roles=[Role.WARD]),
        StaffMember(id="doc_b", name="B", eligible_roles=[Role.ICCU]),
        StaffMember(id="doc_c", name="C", eligible_roles=[Role.WARD]),
    ]
    # Only doc_a has a row
    rows = [
        ("doc_a", "A", "2026-03-15", "Sunday", "blocked", "no", ""),
    ]
    path = tmp_path / "requests.xlsx"
    _write_request_file(path, rows)

    requests = parse_requests(path, staff, 2026, 3)
    # doc_b and doc_c should each get 31 default days
    doc_b_requests = [r for r in requests if r.staff_id == "doc_b"]
    doc_c_requests = [r for r in requests if r.staff_id == "doc_c"]
    assert len(doc_b_requests) == 31
    assert len(doc_c_requests) == 31
    assert all(r.request_type == RequestType.AVAILABLE for r in doc_b_requests)


def test_empty_file_all_defaults(tmp_path):
    staff = _make_staff()
    path = tmp_path / "requests.xlsx"
    _write_request_file(path, [])

    requests = parse_requests(path, staff, 2026, 3)
    # Both staff get 31 default days each
    assert len(requests) == 62
    assert all(r.request_type == RequestType.AVAILABLE for r in requests)
