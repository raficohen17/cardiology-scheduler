# Shift Scheduler — Hospital Cardiology Department

## Overview

A Python CLI tool that automates monthly shift scheduling for a hospital cardiology department. Uses a hybrid DSPy + OR-Tools architecture: a DSPy ReAct agent orchestrates the pipeline (interpreting requests, handling ambiguity, explaining decisions) while a CP-SAT constraint solver handles deterministic schedule optimization.

## Context

The department currently manages ~40 staff members across ~9 rotation types (catheterization lab, ICCU, ward duty, on-call I/II, half on-call, interns, interim visits, interim standby). Scheduling is done manually by a coordinator ("shaliash") using spreadsheets — a process that takes significant time and is error-prone.

## Goals

1. **Collect requests**: Staff submit monthly availability/constraints via a standardized Excel template.
2. **Interpret requests**: DSPy agent interprets ambiguous entries and Hebrew free-text using an LLM.
3. **Generate schedules**: CP-SAT solver produces valid, fair monthly schedules satisfying all hard constraints and optimizing soft preferences.
4. **Handle infeasibility**: Agent reasons about constraint relaxation when no valid schedule exists.
5. **Output Excel**: Produce an Excel workbook matching the department's expected schedule format.

## Key Design Decisions

- **Architecture**: Hybrid DSPy ReAct agent + OR-Tools CP-SAT solver as tool.
- **I/O**: Excel in (requests), Excel out (schedule). No web UI in v1.
- **Staff config**: YAML file defining staff members, their eligible roles, shift limits, and static constraints.
- **Fairness**: Balanced within the generated month. No multi-month historical tracking in v1.
- **Language**: Python. CLI interface.

## Rotation Types

| Role | Hebrew | Description |
|------|--------|-------------|
| Catheterization | צנתורים | Cath lab operator for the day |
| Ward/System | מערך | Ward duty |
| ICCU | ICCU | Intensive Cardiac Care Unit |
| On-call I | תורן I | Primary on-call doctor |
| Half on-call | חצי תורן | Half-shift on-call |
| On-call II | תורן II | Secondary on-call doctor |
| Intern | סטאג'ר | Intern on-call |
| Interim visit | ביקור ביניים | Interim rounds |
| Interim standby | כונן ביניים | Standby duty |
