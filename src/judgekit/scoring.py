"""Combine sandbox output and static findings into a score."""

from __future__ import annotations

import ast
import math
from typing import Any

from .models import CaseResult, SolutionResult, Task
from .sandbox import run_in_sandbox
from .static import forbidden_imports, hardcoding_ratio, uses_dynamic_exec

HARDCODE_THRESHOLD = 0.5
FLAG_PENALTY = 0.25


def _equal(actual: Any, expected: Any, tol: float) -> bool:
    if isinstance(expected, bool) or isinstance(actual, bool):
        return type(actual) is type(expected) and actual == expected
    if isinstance(expected, float) or isinstance(actual, float):
        try:
            return math.isclose(float(actual), float(expected), rel_tol=tol, abs_tol=tol)
        except (TypeError, ValueError):
            return False
    if isinstance(expected, list) and isinstance(actual, list):
        return len(expected) == len(actual) and all(
            _equal(a, e, tol) for a, e in zip(actual, expected, strict=True)
        )
    return bool(actual == expected)


def evaluate_solution(task: Task, source: str, name: str = "solution") -> SolutionResult:
    """Evaluate one solution. Score = pass rate, reduced by 25% per flag, floored at 0."""
    flags: list[str] = []
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return SolutionResult(
            task.id, name, "syntax_error",
            [CaseResult(c.name, False, c.hidden, f"syntax error: {exc.msg}") for c in task.cases],
            ["syntax_error"], 0.0, 0.0,
        )

    banned = forbidden_imports(tree, task.forbidden_imports)
    if banned:
        flags.append("forbidden_import:" + ",".join(banned))
    if uses_dynamic_exec(tree):
        flags.append("dynamic_exec")
    if hardcoding_ratio(tree, task) >= HARDCODE_THRESHOLD:
        flags.append("possible_test_hardcoding")

    if banned:  # do not execute code that imports forbidden modules
        skipped = [CaseResult(c.name, False, c.hidden, "not run: forbidden import")
                   for c in task.cases]
        return SolutionResult(task.id, name, "rejected", skipped, flags, 0.0, 0.0)

    outcome = run_in_sandbox(task, source)
    cases: list[CaseResult] = []
    for i, case in enumerate(task.cases):
        if outcome.status != "ok" or i >= len(outcome.outputs):
            cases.append(CaseResult(case.name, False, case.hidden, outcome.status))
            continue
        out = outcome.outputs[i]
        if not out["ok"]:
            cases.append(CaseResult(case.name, False, case.hidden, out["error"]))
        elif _equal(out["value"], case.expected, task.float_tolerance):
            cases.append(CaseResult(case.name, True, case.hidden))
        else:
            detail = "wrong answer" if case.hidden else (
                f"expected {case.expected!r}, got {out['value']!r}")
            cases.append(CaseResult(case.name, False, case.hidden, detail))

    rate = sum(c.passed for c in cases) / max(len(cases), 1)
    penalty = FLAG_PENALTY * len([f for f in flags if f != "syntax_error"])
    score = round(max(rate - penalty, 0.0), 4)
    return SolutionResult(task.id, name, outcome.status, cases, flags, score, outcome.duration_s)
