## ADDED Requirements

### Requirement: Generate command

The CLI MUST provide a generate command that takes month, staff config path, requests path, and output path, then runs the full pipeline and writes the schedule Excel file.

#### Scenario: Successful generation
- **GIVEN** valid staff_config.yaml and filled requests.xlsx and month 2026-03
- **WHEN** running shift-scheduler generate with all required arguments
- **THEN** schedule.xlsx is created with a valid schedule and exit code is 0

#### Scenario: Infeasible schedule
- **GIVEN** conflicting constraints that make scheduling impossible
- **WHEN** running shift-scheduler generate
- **THEN** the CLI prints a clear error message explaining which constraints conflict and exits with code 1

### Requirement: Template command

The CLI MUST provide a template command that generates a blank request Excel template for a given month and staff config.

#### Scenario: Template generation
- **GIVEN** a staff config with 10 people and month 2026-04
- **WHEN** running shift-scheduler template with config and month arguments
- **THEN** an xlsx file is created with 300 rows and all status set to available

### Requirement: Validate command

The CLI MUST provide a validate command that checks a request file against a staff config without generating a schedule.

#### Scenario: Valid requests
- **WHEN** running shift-scheduler validate with a valid request file
- **THEN** it prints Requests valid and exits with code 0

#### Scenario: Invalid requests
- **GIVEN** a request file with 2 errors such as unknown staff and bad date
- **WHEN** running validate
- **THEN** it prints both errors and exits with code 1

### Requirement: Solver time limit option

The generate command MUST accept an optional --time-limit flag in seconds with default 30.

#### Scenario: Custom time limit
- **WHEN** running shift-scheduler generate with --time-limit 60
- **THEN** the solver is given 60 seconds to find the optimal solution
