## ADDED Requirements

### Requirement: Parse request Excel template

The system MUST parse a standardized Excel file where each row represents one staff-day with columns: staff_id, name, date, day_of_week, status (available/blocked/vacation/conference), preferred (yes/no), notes.

#### Scenario: Valid request file parsed
- **GIVEN** an Excel file with 10 staff and 31 days totaling 310 rows, all valid
- **WHEN** the ingestion module processes the file
- **THEN** it returns 310 DayRequest objects with correct fields

#### Scenario: Status column with invalid value
- **GIVEN** a request file where row 15 has status set to an invalid value
- **WHEN** the ingestion module processes the file
- **THEN** it raises an IngestionError citing row 15 and listing valid status values

### Requirement: Validate staff IDs against config

The system MUST reject request files containing staff_ids that do not exist in the staff configuration.

#### Scenario: Unknown staff_id in requests
- **GIVEN** a request file referencing a staff_id not in the config
- **WHEN** validated against the staff config
- **THEN** it raises an IngestionError naming the unknown staff_id

### Requirement: Validate dates within target month

The system MUST reject request rows with dates that fall outside the target scheduling month.

#### Scenario: Date outside target month
- **GIVEN** a request file for March 2026 containing a row with date 2026-04-01
- **WHEN** the ingestion module processes the file
- **THEN** it raises an IngestionError citing the out-of-range date

### Requirement: Handle missing requests gracefully

The system MUST default all days to available for any staff member who has no rows in the request file.

#### Scenario: Staff member with no request rows
- **GIVEN** a staff config with 5 people but requests only for 4
- **WHEN** processed
- **THEN** the 5th person gets DayRequest with status available for every day of the month

### Requirement: LLM-assisted interpretation of ambiguous requests

The DSPy agent MUST use the LLM to interpret ambiguous or Hebrew free-text entries in the notes column and convert them into structured constraint types.

#### Scenario: Hebrew free-text note interpreted
- **GIVEN** a request row with notes containing Hebrew text describing a partial-day constraint
- **WHEN** the agent processes the requests
- **THEN** the note is interpreted into the appropriate structured constraint type
