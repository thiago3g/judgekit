"""Render results as JSON and Markdown."""

from __future__ import annotations

import json
from dataclasses import asdict

from .models import Report, SolutionResult


def to_json(report: Report) -> str:
    data = [{**asdict(r), "passed": r.passed, "total": len(r.cases)} for r in report.results]
    return json.dumps(data, indent=2)


def _row(r: SolutionResult) -> str:
    flags = ", ".join(r.flags) or "-"
    return (f"| {r.task_id} | {r.solution} | {r.passed}/{len(r.cases)} | {r.score:.2f} "
            f"| {r.status} | {flags} |")


def to_markdown(report: Report) -> str:
    lines = [
        "# judgekit report",
        "",
        "| Task | Solution | Passed | Score | Status | Flags |",
        "|---|---|---|---|---|---|",
        *[_row(r) for r in report.results],
        "",
    ]
    failing = [r for r in report.results if any(not c.passed and not c.hidden for c in r.cases)]
    if failing:
        lines.append("## Visible-case failures")
        for r in failing:
            lines.append(f"### {r.task_id} / {r.solution}")
            lines += [f"- `{c.name}`: {c.detail}" for c in r.cases if not c.passed and not c.hidden]
        lines.append("")
    return "\n".join(lines)
