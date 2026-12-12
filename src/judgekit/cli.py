"""Command line interface: ``judgekit run TASKS_DIR SOLUTIONS_DIR``.

Layout: SOLUTIONS_DIR/<task_id>/<name>.py, one file per candidate solution.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .models import Report, SolutionResult, Task
from .report import to_json, to_markdown
from .scoring import evaluate_solution


def run(tasks_dir: Path, solutions_dir: Path) -> Report:
    results: list[SolutionResult] = []
    for task_file in sorted(tasks_dir.glob("*.json")):
        task = Task.from_file(task_file)
        for sol in sorted((solutions_dir / task.id).glob("*.py")):
            results.append(evaluate_solution(task, sol.read_text(encoding="utf-8"), sol.stem))
    return Report(results)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="judgekit", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="evaluate all solutions")
    r.add_argument("tasks_dir", type=Path)
    r.add_argument("solutions_dir", type=Path)
    r.add_argument("--out", type=Path, help="directory for report.md and report.json")
    args = p.parse_args(argv)

    if sys.platform == "win32":
        p.error("judgekit needs a POSIX system (resource limits); use WSL or Linux/macOS")
    report = run(args.tasks_dir, args.solutions_dir)
    md = to_markdown(report)
    print(md)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "report.md").write_text(md, encoding="utf-8")
        (args.out / "report.json").write_text(to_json(report), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
