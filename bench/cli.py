"""CLI entry point for the benchmark harness.

Usage:
    python -m bench run --suite basic --models qwen2.5-7b-instruct
    python -m bench run --suite basic --models qwen2.5-7b-instruct,claude-sonnet-4-6
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

from bench.runner import run_task, TaskResult

TASKS_DIR = Path(__file__).parent / "tasks"
RESULTS_DIR = Path(__file__).parent.parent / "results"


def load_suite(suite_name: str) -> dict:
    """Load a task suite YAML file."""
    path = TASKS_DIR / f"{suite_name}.yaml"
    if not path.exists():
        print(f"Error: Suite file not found: {path}", file=sys.stderr)
        sys.exit(1)
    with open(path) as f:
        return yaml.safe_load(f)


def parse_models(models_str: str) -> list[str]:
    """Parse comma-separated model names."""
    models = [m.strip() for m in models_str.split(",") if m.strip()]
    if not models:
        print("Error: No models specified", file=sys.stderr)
        sys.exit(1)
    return models


def write_results(results: list[TaskResult], suite_name: str, model: str) -> Path:
    """Write results as JSONL to a timestamped file."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    # Sanitize model name for filename
    safe_model = model.replace("/", "-").replace(":", "-")
    path = RESULTS_DIR / f"{ts}_{suite_name}_{safe_model}.jsonl"
    with open(path, "w") as f:
        for r in results:
            f.write(json.dumps(r.to_dict()) + "\n")
    return path


def print_comparison_table(all_results: dict[str, list[TaskResult]]) -> None:
    """Print a comparison table to stdout."""
    if not all_results:
        return

    models = list(all_results.keys())
    # Get task names from first model's results
    task_names = [r.task_name for r in next(iter(all_results.values()))]

    # Header
    model_col_width = max(len(m) for m in models)
    task_col_width = max(len(t) for t in task_names)
    col_width = max(model_col_width, 12)

    header = f"{'Task':<{task_col_width}}"
    for model in models:
        header += f"  {model:>{col_width}}"
    print()
    print(header)
    print("-" * len(header))

    # Per-task rows
    for task_name in task_names:
        row = f"{task_name:<{task_col_width}}"
        for model in models:
            result = next(
                (r for r in all_results[model] if r.task_name == task_name), None
            )
            if result is None:
                cell = "—"
            elif result.error:
                cell = "ERR"
            else:
                cell = f"{'PASS' if result.score else 'FAIL'} {result.latency_ms}ms"
            row += f"  {cell:>{col_width}}"
        print(row)

    # Summary row
    print("-" * len(header))
    row = f"{'TOTAL':<{task_col_width}}"
    for model in models:
        results = all_results[model]
        passed = sum(1 for r in results if r.score == 1)
        total = len(results)
        avg_ms = (
            sum(r.latency_ms for r in results if r.error is None) // max(1, total)
        )
        cell = f"{passed}/{total} {avg_ms}ms"
        row += f"  {cell:>{col_width}}"
    print(row)
    print()


def cmd_run(args: argparse.Namespace) -> None:
    """Execute the 'run' subcommand."""
    suite = load_suite(args.suite)
    models = parse_models(args.models)
    tasks = suite["tasks"]

    print(f"Suite: {suite.get('suite', args.suite)} ({len(tasks)} tasks)")
    print(f"Models: {', '.join(models)}")
    print()

    all_results: dict[str, list[TaskResult]] = {}

    for model in models:
        print(f"Running {model}...")
        results = []
        for task in tasks:
            result = run_task(task, model)
            status = "PASS" if result.score else "FAIL"
            if result.error:
                status = f"ERR: {result.error[:50]}"
            print(f"  {task['name']}: {status} ({result.latency_ms}ms)")
            results.append(result)

        path = write_results(results, args.suite, model)
        print(f"  Results: {path}")
        all_results[model] = results

    print_comparison_table(all_results)

    # Write comparison JSON
    if len(models) > 1:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        comp_path = RESULTS_DIR / f"{ts}_{args.suite}_comparison.json"
        comparison = {}
        for model, results in all_results.items():
            passed = sum(1 for r in results if r.score == 1)
            comparison[model] = {
                "passed": passed,
                "total": len(results),
                "score": f"{passed}/{len(results)}",
                "avg_latency_ms": sum(r.latency_ms for r in results) // max(1, len(results)),
            }
        with open(comp_path, "w") as f:
            json.dump(comparison, f, indent=2)
        print(f"Comparison: {comp_path}")


def main():
    parser = argparse.ArgumentParser(
        prog="bench",
        description="LLM tool-calling benchmark harness",
    )
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="Run benchmark suite")
    run_parser.add_argument(
        "--suite",
        required=True,
        help="Name of task suite (e.g., 'basic')",
    )
    run_parser.add_argument(
        "--models",
        required=True,
        help="Comma-separated model names (e.g., 'qwen2.5-7b-instruct,claude-sonnet-4-6')",
    )

    args = parser.parse_args()

    if args.command == "run":
        cmd_run(args)
    else:
        parser.print_help()
        sys.exit(1)
