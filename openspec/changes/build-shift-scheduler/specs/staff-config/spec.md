## ADDED Requirements

### Requirement: Load staff roster from YAML

The system MUST load a staff configuration file in YAML format containing the complete roster of staff members, their unique identifiers, display names, eligible roles, and per-person constraints.

#### Scenario: Valid staff config loads successfully
- **GIVEN** a YAML file with 3 staff members, each with name, id, and eligible_roles
- **WHEN** the config loader processes the file
- **THEN** it returns a list of 3 StaffMember objects with all fields populated

#### Scenario: Missing required field produces clear error
- **GIVEN** a YAML file where one staff member is missing the eligible_roles field
- **WHEN** the config loader processes the file
- **THEN** it raises a ConfigError naming the staff member and the missing field

#### Scenario: Invalid role name produces clear error
- **GIVEN** a YAML file where a staff member has eligible_roles containing an invalid role name
- **WHEN** the config loader processes the file
- **THEN** it raises a ConfigError listing the invalid role and valid options

### Requirement: Define all 9 rotation roles as an enum

The system MUST define exactly 9 rotation roles: catheterization, ward, iccu, oncall_i, half_oncall, oncall_ii, intern, interim_visit, interim_standby. Each role MUST map to its Hebrew display name.

#### Scenario: All roles are defined
- **GIVEN** the Role enum
- **WHEN** listing all values
- **THEN** exactly 9 roles are present matching the department rotation types

### Requirement: Per-staff constraints in config

Each staff member's config MUST support optional constraints: max_shifts_per_week (default 5) and max_consecutive_days (default 6).

#### Scenario: Defaults applied when omitted
- **GIVEN** a staff member config without max_shifts_per_week
- **WHEN** loaded
- **THEN** max_shifts_per_week is 5

#### Scenario: Explicit override respected
- **GIVEN** a staff member config with max_shifts_per_week set to 3
- **WHEN** loaded
- **THEN** max_shifts_per_week is 3
