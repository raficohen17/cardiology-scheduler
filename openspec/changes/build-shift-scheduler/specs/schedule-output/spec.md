## ADDED Requirements

### Requirement: Output schedule as Excel workbook

The system MUST render a Schedule object into an Excel workbook with a main schedule sheet organized in weekly blocks (Sunday-Saturday), with rows per role within each block and staff names in cells.

#### Scenario: Full month rendered correctly
- **GIVEN** a solved schedule for March 2026 with 31 days and 9 roles
- **WHEN** the output renderer produces an Excel file
- **THEN** the file has 5 weekly blocks each with 9 role rows and every cell contains a staff name

#### Scenario: Partial final week handled
- **GIVEN** a month ending on Wednesday with 3 remaining days
- **WHEN** rendered
- **THEN** the final weekly block has 3 filled columns and 4 empty columns

### Requirement: Include summary statistics

The output workbook MUST include a summary section showing per-person shift counts broken down by role, total shifts, and weekend shift counts.

#### Scenario: Summary matches schedule
- **GIVEN** a schedule where staff A has 5 catheterization shifts and 2 weekend shifts
- **WHEN** the summary is generated
- **THEN** staff A row shows catheterization=5 and weekends=2 and the correct total

### Requirement: Hebrew headers and RTL formatting

The output MUST use Hebrew role names as row headers and support right-to-left text direction for Hebrew content.

#### Scenario: Hebrew role names displayed
- **GIVEN** a schedule output
- **WHEN** opened in Excel
- **THEN** role rows are labeled with Hebrew names for all 9 rotation types
