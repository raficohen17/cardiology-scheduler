## ADDED Requirements

### Requirement: Generate feasible schedule satisfying hard constraints

The CP-SAT solver MUST produce a schedule where every role is filled every day by exactly one eligible person, no person is assigned to more than one role per day, and blocked/vacation/conference days are never assigned.

#### Scenario: Small feasible instance
- **GIVEN** 5 staff eligible for 2 roles, 7 days, no blocked days
- **WHEN** the solver runs
- **THEN** a valid schedule is returned with all 14 slots filled and no double assignments

#### Scenario: Infeasible instance due to insufficient staff
- **GIVEN** 1 staff member eligible for a role, 7 days, 3 of them blocked, and the role requires daily coverage
- **WHEN** the solver runs
- **THEN** it returns an infeasibility result with diagnostic information about which role and days cannot be covered

### Requirement: Enforce max consecutive days constraint

The solver MUST ensure no staff member is assigned shifts for more than max_consecutive_days consecutive days.

#### Scenario: Consecutive days limit respected
- **GIVEN** a staff member with max_consecutive_days set to 3
- **WHEN** the solver generates a schedule
- **THEN** that person never has more than 3 assigned days in a row

### Requirement: Optimize for within-month fairness

The solver MUST minimize the maximum difference in total shift count between any two staff members eligible for the same role group.

#### Scenario: Balanced shift distribution
- **GIVEN** 4 staff equally eligible for oncall_i and 28 days
- **WHEN** the solver generates a schedule
- **THEN** each person gets 7 plus or minus 1 oncall shifts

### Requirement: Optimize for weekend fairness

The solver MUST distribute Friday and Saturday shifts as equally as possible among eligible staff.

#### Scenario: Weekend balance
- **GIVEN** 5 staff eligible for a role and a month with 4 weekends
- **WHEN** the solver generates a schedule
- **THEN** no person has more than 2 weekend shifts while another has 0

### Requirement: Respect soft preferences

The solver MUST avoid assigning shifts on not_preferred days and favor preferred days when feasible.

#### Scenario: Preference respected when possible
- **GIVEN** staff A marks day 5 as not_preferred and staff B marks day 5 as preferred and both are eligible for the same role on day 5
- **WHEN** the solver generates a schedule
- **THEN** staff B is assigned to day 5 all else being equal

### Requirement: Configurable solver time limit

The solver MUST accept a time limit parameter with default 30 seconds and return the best solution found within that limit.

#### Scenario: Solver respects time limit
- **GIVEN** a time limit of 5 seconds
- **WHEN** the solver runs on a large instance
- **THEN** it returns within approximately 5 seconds with the best solution found or an infeasibility result

### Requirement: DSPy tool wrapper for solver

The solver MUST be wrapped as a DSPy-compatible tool that the ReAct agent can invoke. The tool MUST accept structured constraint input and return either a schedule or an infeasibility diagnosis with actionable suggestions.

#### Scenario: Agent invokes solver tool successfully
- **GIVEN** the DSPy agent has structured constraints from parsed requests
- **WHEN** the agent calls the solver tool
- **THEN** the tool returns a schedule object that the agent can inspect and validate

#### Scenario: Agent handles solver infeasibility
- **GIVEN** the solver tool returns an infeasibility result
- **WHEN** the agent receives the result
- **THEN** the agent can reason about which constraints to relax and retry with modified constraints
