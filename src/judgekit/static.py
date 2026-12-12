"""Static checks on a solution's source: forbidden imports and test-hardcoding."""

from __future__ import annotations

import ast
from typing import Any

from .models import Task


def forbidden_imports(tree: ast.AST, banned: tuple[str, ...]) -> list[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module.split(".")[0]]
        else:
            continue
        found.update(n for n in names if n in banned)
    return sorted(found)


def uses_dynamic_exec(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in {"eval", "exec", "compile", "__import__"}:
                return True
    return False


def _literal_values(tree: ast.AST) -> list[Any]:
    out: list[Any] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Constant, ast.List, ast.Tuple, ast.Dict, ast.Set)):
            try:
                out.append(ast.literal_eval(node))
            except (ValueError, TypeError, SyntaxError):
                continue
    return out


def hardcoding_ratio(tree: ast.AST, task: Task) -> float:
    """Share of test inputs that appear verbatim as literals in the source.

    A solution that embeds the test inputs (usually next to their answers) is probably
    memorising them. Trivial inputs (empty, single-character, bool, None, small ints) are ignored,
    and at least 3 non-trivial inputs are needed before the ratio is reported (else 0.0).
    """
    lits = _literal_values(tree)
    candidates: list[Any] = []
    for case in task.cases:
        for arg in case.args:
            if isinstance(arg, bool) or arg is None:
                continue
            if isinstance(arg, (str, list, tuple, dict)) and len(arg) < 2:
                continue
            if isinstance(arg, (int, float)) and abs(arg) < 10:
                continue
            candidates.append(arg)
            break
    if len(candidates) < 3:
        return 0.0
    hits = sum(1 for c in candidates if any(type(x) is type(c) and x == c for x in lits))
    return hits / len(candidates)
