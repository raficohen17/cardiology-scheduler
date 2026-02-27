"""CLI entry point for the shift scheduler."""

from __future__ import annotations

import calendar
import sys
from datetime import date

import click

from shift_scheduler.agent import SchedulingAgent
from shift_scheduler.config import ConfigError, load_staff_config
from shift_scheduler.ingestion import IngestionError, parse_requests
from shift_scheduler.models import Role
from shift_scheduler.output import render_schedule
from shift_scheduler.template import generate_template


@click.group()
def main():
    """Shift Scheduler — Hospital Cardiology Department."""


@main.command()
@click.option("--month", required=True, help="Target month (YYYY-MM)")
@click.option("--config", required=True, type=click.Path(exists=True), help="Staff config YAML path")
@click.option("--requests", "requests_path", required=True, type=click.Path(exists=True), help="Requests Excel path")
@click.option("--output", default="schedule.xlsx", help="Output Excel path")
@click.option("--time-limit", default=30, type=int, help="Solver time limit in seconds")
@click.option("--model", default=None, help="LLM model name for DSPy agent (optional)")
def generate(month, config, requests_path, output, time_limit, model):
    """Generate a monthly schedule from staff config and requests."""
    year, month_num = _parse_month(month)

    # Configure LLM if specified
    if model:
        try:
            import dspy
            lm = dspy.LM(model)
            dspy.configure(lm=lm)
            click.echo(f"Using LLM: {model}")
        except Exception as e:
            click.echo(f"Warning: Could not configure LLM '{model}': {e}", err=True)

    try:
        staff = load_staff_config(config)
    except ConfigError as e:
        click.echo(f"Config error: {e}", err=True)
        sys.exit(1)

    try:
        requests = parse_requests(requests_path, staff, year, month_num)
    except IngestionError as e:
        click.echo(f"Request error: {e}", err=True)
        sys.exit(1)

    num_days = calendar.monthrange(year, month_num)[1]
    dates = [date(year, month_num, d) for d in range(1, num_days + 1)]

    click.echo(f"Generating schedule for {year}-{month_num:02d} with {len(staff)} staff...")

    agent = SchedulingAgent(staff, dates, requests)
    result = agent.generate(time_limit=time_limit)

    if not result.feasible:
        click.echo(f"Error: {result.diagnosis}", err=True)
        sys.exit(1)

    render_schedule(result.assignments, staff, year, month_num, output)
    click.echo(f"Schedule written to {output}")
    _print_fairness_summary(result, staff)


@main.command()
@click.option("--month", required=True, help="Target month (YYYY-MM)")
@click.option("--config", required=True, type=click.Path(exists=True), help="Staff config YAML path")
@click.option("--output", default="requests_template.xlsx", help="Output template path")
def template(month, config, output):
    """Generate a blank request template for staff to fill in."""
    year, month_num = _parse_month(month)

    try:
        staff = load_staff_config(config)
    except ConfigError as e:
        click.echo(f"Config error: {e}", err=True)
        sys.exit(1)

    generate_template(staff, year, month_num, output)
    click.echo(f"Template written to {output} ({len(staff)} staff, {calendar.monthrange(year, month_num)[1]} days)")


@main.command()
@click.option("--config", required=True, type=click.Path(exists=True), help="Staff config YAML path")
@click.option("--requests", "requests_path", required=True, type=click.Path(exists=True), help="Requests Excel path")
@click.option("--month", required=True, help="Target month (YYYY-MM)")
def validate(config, requests_path, month):
    """Validate a request file against staff config."""
    year, month_num = _parse_month(month)

    try:
        staff = load_staff_config(config)
    except ConfigError as e:
        click.echo(f"Config error: {e}", err=True)
        sys.exit(1)

    try:
        parse_requests(requests_path, staff, year, month_num)
    except IngestionError as e:
        click.echo(f"{e}", err=True)
        sys.exit(1)

    click.echo("Requests valid")


def _parse_month(month_str: str) -> tuple[int, int]:
    try:
        parts = month_str.split("-")
        return int(parts[0]), int(parts[1])
    except (IndexError, ValueError):
        click.echo(f"Invalid month format: '{month_str}'. Use YYYY-MM.", err=True)
        sys.exit(1)


def _print_fairness_summary(result, staff):
    """Print a brief fairness summary to stdout."""
    from collections import Counter

    counts = Counter(a.staff_id for a in result.assignments)
    weekend_counts = Counter()
    for a in result.assignments:
        if a.date.weekday() in (4, 5):
            weekend_counts[a.staff_id] += 1

    click.echo(f"\nSolve time: {result.solve_time_seconds:.1f}s")
    click.echo(f"Total assignments: {len(result.assignments)}")

    if counts:
        click.echo(f"Shifts per person: min={min(counts.values())}, max={max(counts.values())}")
    if weekend_counts:
        click.echo(f"Weekend shifts: min={min(weekend_counts.values())}, max={max(weekend_counts.values())}")

    if result.diagnosis:
        click.echo(f"Note: {result.diagnosis}")
