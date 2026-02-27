"""YAML staff configuration loader."""

from __future__ import annotations

from pathlib import Path

import yaml

from shift_scheduler.models import Role, StaffMember


class ConfigError(Exception):
    """Raised when staff configuration is invalid."""


def load_staff_config(path: str | Path) -> list[StaffMember]:
    """Load staff roster from a YAML file.

    Expected format:
        staff:
          - id: doc_a
            name: "דוקטור א"
            eligible_roles: [catheterization, iccu]
            max_shifts_per_week: 5        # optional, default 5
            max_consecutive_days: 6       # optional, default 6
    """
    path = Path(path)
    with open(path) as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict) or "staff" not in data:
        raise ConfigError(f"Config file must contain a 'staff' key: {path}")

    valid_roles = {r.value for r in Role}
    staff_list: list[StaffMember] = []

    for i, entry in enumerate(data["staff"]):
        _validate_required_fields(entry, i)
        roles = _parse_roles(entry, valid_roles)
        staff_list.append(
            StaffMember(
                id=entry["id"],
                name=entry["name"],
                eligible_roles=roles,
                max_shifts_per_week=entry.get("max_shifts_per_week", 5),
                max_consecutive_days=entry.get("max_consecutive_days", 6),
            )
        )

    return staff_list


def _validate_required_fields(entry: dict, index: int) -> None:
    for field in ("id", "name", "eligible_roles"):
        if field not in entry:
            identifier = entry.get("id", entry.get("name", f"entry #{index}"))
            raise ConfigError(
                f"Staff member '{identifier}' is missing required field: {field}"
            )


def _parse_roles(entry: dict, valid_roles: set[str]) -> list[Role]:
    roles: list[Role] = []
    for role_str in entry["eligible_roles"]:
        if role_str not in valid_roles:
            raise ConfigError(
                f"Staff member '{entry['id']}' has invalid role: '{role_str}'. "
                f"Valid roles: {sorted(valid_roles)}"
            )
        roles.append(Role(role_str))
    return roles
