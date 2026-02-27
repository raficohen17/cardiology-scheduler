## Context

A hospital cardiology department manually schedules ~40 staff across 9 rotation types monthly. The current process uses Excel spreadsheets: staff submit requests via one workbook, a coordinator manually assembles the schedule in another. The schedule goes through multiple drafts before finalization.

The two existing Excel files show:
- `requests.xlsx`: Staff availability requests (blocked days, vacations, preferences) in a side-by-side layout with Hebrew text
- `CONANUIOT AND TORANUIOT...xlsx`: The final schedule with 12 sheets covering different rotation types, plus historical fairness tracking

## Goals / Non-Goals

**Goals:**
- Hybrid LLM+solver architecture: DSPy agent for reasoning, CP-SAT for optimization
- LLM interprets ambiguous requests, handles Hebrew text, explains scheduling decisions
- Deterministic constraint solving via CP-SAT (exposed as a DSPy tool)
- Agent can reason about infeasibility and suggest constraint relaxations
- Produce Excel output matching the department's familiar format
- Fair distribution of shifts within each generated month

**Non-Goals:**
- Web UI or mobile interface (v1 is CLI only)
- Multi-month fairness tracking (only balance within the current month)
- Real-time editing or collaboration features
- Email/notification system
- Fine-tuning or training custom models

## Decisions

**DSPy + CP-SAT hybrid architecture**: The LLM (via DSPy ReAct) handles what traditional code struggles with — interpreting Hebrew free-text requests, resolving ambiguity, explaining decisions, reasoning about constraint relaxation when infeasible. The CP-SAT solver handles what LLMs struggle with — deterministic constraint satisfaction over large combinatorial spaces. Each component does what it's best at.

**DSPy ReAct agent with solver tool**: The agent loop:
1. Receives staff config + parsed requests
2. Structures constraints from requests (using LLM to interpret ambiguous entries)
3. Calls CP-SAT solver tool with structured constraints
4. If infeasible: reasons about which constraints to relax, explains trade-offs, retries
5. If feasible: validates the schedule and generates explanation

**CP-SAT solver as a DSPy tool**: The solver is wrapped as a callable tool that the agent invokes. Input: structured constraints (staff, roles, days, blocked days, preferences). Output: schedule assignments or infeasibility diagnosis. This keeps the solver deterministic while letting the agent orchestrate.

**Solver model**: Boolean decision variable `assignment[staff][day][role]` with hard constraints (coverage, eligibility, blocked days, no double duty) and weighted soft objective (fairness, weekend balance, preferences, consecutive penalty).

**OR-Tools CP-SAT**: Free, well-documented, handles mixed hard/soft constraints natively. Best Python constraint solver available.

**Excel in/out**: Zero adoption friction. YAML only for staff config since it changes less frequently.

**Architecture:**

```
                    DSPy ReAct Agent
                    ┌─────────────────────────────┐
                    │  1. Interpret requests (LLM) │
                    │  2. Structure constraints     │
staff_config.yaml ──┤  3. Call solver tool          ├──► schedule.xlsx
requests.xlsx ──────┤  4. Handle infeasibility      │
                    │  5. Explain decisions          │
                    └──────────┬──────────────────┘
                               │ tool call
                    ┌──────────▼──────────────────┐
                    │     CP-SAT Solver Tool       │
                    │  (deterministic optimization) │
                    └─────────────────────────────┘
```

**File structure:**

```
shift_scheduler/
├── __init__.py
├── cli.py              # Click CLI entry point
├── models.py           # Data classes (StaffMember, DayRequest, Role, etc.)
├── config.py           # YAML config loader
├── ingestion.py        # Excel request parser
├── solver.py           # CP-SAT solver (standalone + DSPy tool wrapper)
├── agent.py            # DSPy ReAct agent orchestrating the pipeline
├── output.py           # Excel output renderer
├── template.py         # Request template generator
└── tests/
    ├── test_config.py
    ├── test_ingestion.py
    ├── test_solver.py
    ├── test_agent.py
    ├── test_output.py
    └── conftest.py
```

**Dependencies:**
- `dspy` — DSPy framework for LLM agent
- `ortools` — Google OR-Tools CP-SAT solver
- `openpyxl` — Excel read/write
- `pyyaml` — YAML config parsing
- `click` — CLI framework
- `pytest` — Testing

## Risks / Trade-offs

- **LLM cost**: Each schedule generation requires LLM API calls. Mitigation: use a fast/cheap model (Haiku or similar), minimize agent iterations by making the solver tool interface clean.
- **Non-determinism**: The LLM layer introduces variability. Mitigation: the solver itself is deterministic; the LLM only handles interpretation and orchestration. Same structured constraints always produce the same schedule.
- **Latency**: LLM calls add latency vs pure solver. Mitigation: most time is in the solver anyway (30s default); LLM overhead is a few seconds.
- **Infeasibility**: With ~40 staff and many blocked days, the solver may find no valid schedule. Mitigation: the agent can reason about which constraints to relax and explain trade-offs to the user.
- **Hebrew text handling**: LLMs handle Hebrew well. The agent can interpret Hebrew free-text notes in requests that a pure parser would miss.
- **Output format fidelity**: Matching the exact Excel format requires careful formatting work. Mitigation: iterative refinement with department feedback.
