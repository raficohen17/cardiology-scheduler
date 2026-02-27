## Why

The department coordinator currently spends significant time manually building monthly schedules for ~40 staff across 9 rotation types. The process involves collecting paper/Excel requests, manually cross-referencing constraints, and iterating through multiple drafts (the sample file is "Draft 5"). This is error-prone and time-consuming. A hybrid LLM+solver approach can handle both the ambiguity of human requests and the hard combinatorics of constraint satisfaction.

## What Changes

Build a new Python CLI tool (`shift-scheduler`) using a hybrid DSPy + OR-Tools architecture:
1. **DSPy ReAct agent** orchestrates the pipeline — interprets staff requests (including Hebrew text and ambiguous entries), structures constraints, calls the solver, and explains decisions.
2. **OR-Tools CP-SAT solver** exposed as a DSPy tool — handles the hard combinatorial optimization deterministically.
3. Staff configuration loaded from YAML; requests from a standardized Excel template.
4. Output as an Excel workbook matching the department's existing format.

The LLM handles what it's good at (language understanding, ambiguity resolution, explanation) while the solver handles what it's good at (constraint satisfaction, optimization).

This is a greenfield project — no existing code is modified.

## Capabilities

### New Capabilities
- `staff-config`: Staff roster definition and role eligibility loaded from YAML
- `request-ingestion`: Parse monthly availability requests from Excel, with LLM-assisted interpretation of ambiguous entries
- `schedule-solver`: CP-SAT constraint solver exposed as a DSPy tool, called by a ReAct agent that can reason about infeasibility and retry with relaxed constraints
- `schedule-output`: Render solved schedule as Excel workbook in department format
- `cli-interface`: Command-line interface with generate, template, and validate commands

### Modified Capabilities

## Impact

- New Python package `shift_scheduler` with dependencies: dspy, ortools, openpyxl, pyyaml, click
- LLM API calls required at runtime (cost per invocation depends on model choice)
- New YAML config file format for staff roster
- New Excel template format for monthly requests
- Output Excel format matching the department's existing schedule layout
