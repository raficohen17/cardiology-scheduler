"""Tests for staff configuration loading."""

import pytest
import yaml

from shift_scheduler.config import ConfigError, load_staff_config
from shift_scheduler.models import Role


@pytest.fixture
def config_file(tmp_path):
    """Helper that writes YAML data to a temp file and returns the path."""
    def _write(data):
        path = tmp_path / "staff_config.yaml"
        path.write_text(yaml.dump(data), encoding="utf-8")
        return path
    return _write


def test_valid_config_loads(config_file):
    data = {
        "staff": [
            {"id": "doc_a", "name": "דוקטור א", "eligible_roles": ["catheterization", "iccu"]},
            {"id": "doc_b", "name": "דוקטור ב", "eligible_roles": ["ward"]},
            {"id": "doc_c", "name": "דוקטור ג", "eligible_roles": ["oncall_i"]},
        ]
    }
    staff = load_staff_config(config_file(data))
    assert len(staff) == 3
    assert staff[0].id == "doc_a"
    assert staff[0].eligible_roles == [Role.CATHETERIZATION, Role.ICCU]
    assert staff[1].name == "דוקטור ב"


def test_missing_eligible_roles_raises(config_file):
    data = {
        "staff": [
            {"id": "doc_a", "name": "דוקטור א"},
        ]
    }
    with pytest.raises(ConfigError, match="eligible_roles"):
        load_staff_config(config_file(data))


def test_missing_name_raises(config_file):
    data = {
        "staff": [
            {"id": "doc_a", "eligible_roles": ["ward"]},
        ]
    }
    with pytest.raises(ConfigError, match="name"):
        load_staff_config(config_file(data))


def test_missing_id_raises(config_file):
    data = {
        "staff": [
            {"name": "דוקטור א", "eligible_roles": ["ward"]},
        ]
    }
    with pytest.raises(ConfigError, match="id"):
        load_staff_config(config_file(data))


def test_invalid_role_raises(config_file):
    data = {
        "staff": [
            {"id": "doc_a", "name": "דוקטור א", "eligible_roles": ["catheterization", "made_up_role"]},
        ]
    }
    with pytest.raises(ConfigError, match="made_up_role"):
        load_staff_config(config_file(data))


def test_default_constraints(config_file):
    data = {
        "staff": [
            {"id": "doc_a", "name": "דוקטור א", "eligible_roles": ["ward"]},
        ]
    }
    staff = load_staff_config(config_file(data))
    assert staff[0].max_shifts_per_week == 5
    assert staff[0].max_consecutive_days == 6


def test_explicit_constraint_override(config_file):
    data = {
        "staff": [
            {
                "id": "doc_a",
                "name": "דוקטור א",
                "eligible_roles": ["ward"],
                "max_shifts_per_week": 3,
                "max_consecutive_days": 4,
            },
        ]
    }
    staff = load_staff_config(config_file(data))
    assert staff[0].max_shifts_per_week == 3
    assert staff[0].max_consecutive_days == 4


def test_missing_staff_key_raises(config_file):
    data = {"doctors": []}
    with pytest.raises(ConfigError, match="staff"):
        load_staff_config(config_file(data))


def test_eight_roles_defined():
    assert len(Role) == 8
