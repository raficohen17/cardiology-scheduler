## 1. Project Scaffolding

- [x] 1.1 Create `shift_scheduler/` package with `__init__.py`, `models.py`, `cli.py`, `agent.py`
- [x] 1.2 Create `pyproject.toml` with dependencies (dspy, ortools, openpyxl, pyyaml, click, pytest)
- [x] 1.3 Create `tests/conftest.py` with shared fixtures
- [x] 1.4 Verify: `pip install -e .` succeeds, `pytest` runs with 0 tests collected

## 2. Data Models and Staff Config

- [x] 2.1 Implement `models.py`: `Role` enum (9 roles with Hebrew display names), `StaffMember`, `DayRequest`, `RequestType`, `ScheduleAssignment`, `SolverResult` dataclasses
- [x] 2.2 Implement `config.py`: Load staff roster from YAML, validate required fields and role values
- [x] 2.3 Create sample `staff_config.yaml` with a few test staff members
- [x] 2.4 Write unit tests for config loading (valid config, missing fields, invalid roles, default constraints)
- [x] 2.5 Verify: `pytest tests/test_config.py` — all pass

## 3. Request Template Generator

- [x] 3.1 Implement `template.py`: Generate blank Excel request template for a given month and staff roster
- [x] 3.2 Template format: one row per staff-day with columns staff_id, name, date, day_of_week, status, preferred, notes
- [x] 3.3 Pre-fill all days as "available", highlight weekends
- [x] 3.4 Write unit tests for template generation (correct row count, column headers, weekend highlighting)
- [x] 3.5 Verify: CLI template command produces valid xlsx

## 4. Request Ingestion

- [x] 4.1 Implement `ingestion.py`: Parse request Excel template into `list[DayRequest]`
- [x] 4.2 Validate staff_ids against config, dates within month, status values valid
- [x] 4.3 Default missing staff to "available" for all days
- [x] 4.4 Write unit tests: valid file, unknown staff, bad status value, out-of-range date, missing staff defaults
- [x] 4.5 Verify: `pytest tests/test_ingestion.py` — all pass

## 5. Core Solver — Hard Constraints

- [x] 5.1 Implement `solver.py` with CP-SAT model and boolean decision variables `assignment[staff][day][role]`
- [x] 5.2 Hard constraints: role coverage (exactly 1 per day/role), eligibility, no double duty, blocked days
- [x] 5.3 Return `SolverResult` with schedule or infeasibility diagnosis
- [x] 5.4 Write unit tests with small instances (5 staff, 7 days, 3 roles): feasible case, infeasible case
- [x] 5.5 Verify: `pytest tests/test_solver.py` — all pass

## 6. Solver — Soft Constraints and Fairness

- [x] 6.1 Add weighted objective function: fairness (min-max shift difference), weekend balance, preference respect, consecutive penalty
- [x] 6.2 Add max_consecutive_days constraint
- [x] 6.3 Add configurable time limit parameter (default 30s)
- [x] 6.4 Write unit tests: fairness verification, preference respected when possible, consecutive limit enforced
- [x] 6.5 Verify: `pytest tests/test_solver.py` — all pass including fairness tests

## 7. DSPy Agent and Solver Tool

- [x] 7.1 Wrap solver as a DSPy-compatible tool: accepts structured constraints, returns schedule or infeasibility diagnosis
- [x] 7.2 Implement `agent.py` with DSPy RLM agent: interpret requests, structure constraints, call solver tool, handle infeasibility
- [x] 7.3 Add LLM-assisted interpretation of ambiguous/Hebrew notes from request files
- [x] 7.4 Agent retry logic: on infeasibility, reason about constraint relaxation and retry
- [x] 7.5 Write unit tests for agent (mock LLM): successful scheduling, infeasibility handling, ambiguous request interpretation
- [x] 7.6 Verify: `pytest tests/test_agent.py` — all pass

## 8. Excel Output Renderer

- [x] 8.1 Implement `output.py`: Render `Schedule` as Excel workbook with weekly blocks (Sun-Sat), role rows, staff names
- [x] 8.2 Add summary sheet with per-person shift counts by role, weekend counts, totals
- [x] 8.3 Apply Hebrew headers and RTL formatting for Hebrew content
- [x] 8.4 Write unit tests: correct structure, all roles filled, summary matches schedule data
- [x] 8.5 Verify: `pytest tests/test_output.py` — all pass

## 9. CLI Integration

- [x] 9.1 Implement `cli.py` with Click: `generate`, `template`, `validate` commands
- [x] 9.2 Wire up: config loading -> ingestion -> agent (with solver tool) -> output
- [x] 9.3 Add `--time-limit` option and `--model` option for LLM selection
- [x] 9.4 Error handling: clear messages for config errors, ingestion errors, infeasible schedules
- [x] 9.5 Verify: full end-to-end run with sample data produces valid schedule xlsx

## 10. Generate Realistic Test Data

- [x] 10.1 Create `staff_config.yaml` with 24 physicians, each assigned 1-2 eligible roles, ensuring every role has enough eligible staff for daily coverage
- [x] 10.2 Create a `generate_test_data.py` script that produces a filled `requests_march2026.xlsx` for all 24 physicians
- [x] 10.3 Each physician gets 5-10 unavailable days in March: 5 consecutive days as a vacation block, remaining 0-5 days as scattered blocked days
- [x] 10.4 Add some "preferred" and "not_preferred" markers and Hebrew free-text notes for a few physicians
- [x] 10.5 Verify the generated data is valid: run `shift-scheduler validate` against it

## 11. End-to-End Test with Generated Data

- [x] 11.1 Run full pipeline with the 24-physician config and March requests from task 10
- [x] 11.2 Verify output schedule satisfies all hard constraints (coverage, eligibility, no double duty, blocked days respected)
- [x] 11.3 Verify soft constraint metrics: print fairness summary and agent reasoning to stdout
- [x] 11.4 Verify no physician is scheduled during their vacation block or blocked days
- [x] 11.5 Document LLM cost per invocation (model, tokens, iterations) — direct solver path: 0 LLM cost, 0.4s solve time. RLM path cost TBD when tested with --model flag.
