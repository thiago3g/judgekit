from __future__ import annotations

import ast
from pathlib import Path

import pytest

from judgekit import Task, TestCase, evaluate_solution
from judgekit.cli import main, run
from judgekit.report import to_json, to_markdown
from judgekit.scoring import _equal
from judgekit.static import forbidden_imports, hardcoding_ratio, uses_dynamic_exec

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "examples"


def add_task(timeout: float = 3.0, mem: int = 256) -> Task:
    cases = [TestCase([a, b], a + b, name=f"c{i}") for i, (a, b) in enumerate(
        [(1, 2), (10, 20), (-5, 5), (100, 250), (7, 8)])]
    return Task("add", "add two numbers", "add", cases, timeout_s=timeout, memory_mb=mem)


def test_correct_solution_scores_one() -> None:
    r = evaluate_solution(add_task(), "def add(a, b):\n    return a + b\n")
    assert (r.status, r.score, r.passed, r.flags) == ("ok", 1.0, 5, [])


def test_wrong_solution_partial_score() -> None:
    r = evaluate_solution(add_task(), "def add(a, b):\n    return a + b if a < 50 else 0\n")
    assert r.status == "ok" and r.passed == 4 and r.score == 0.8


def test_syntax_error() -> None:
    r = evaluate_solution(add_task(), "def add(a, b)\n    return 1\n")
    assert r.status == "syntax_error" and r.score == 0.0


def test_missing_entrypoint_is_import_error() -> None:
    r = evaluate_solution(add_task(), "def other(a, b):\n    return a + b\n")
    assert r.status == "import_error" and r.score == 0.0


def test_forbidden_import_is_not_executed(tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    src = f"import os\nopen({str(marker)!r}, 'w').close()\ndef add(a, b):\n    return a + b\n"
    r = evaluate_solution(add_task(), src)
    assert r.status == "rejected" and r.score == 0.0
    assert not marker.exists()


def test_infinite_loop_times_out_per_case() -> None:
    r = evaluate_solution(add_task(timeout=2.0), "def add(a, b):\n    while True:\n        pass\n")
    assert r.passed == 0 and all(c.detail == "timeout" for c in r.cases)


def test_exception_is_contained() -> None:
    r = evaluate_solution(add_task(), "def add(a, b):\n    raise ValueError('boom')\n")
    assert r.passed == 0 and "ValueError" in r.cases[0].detail


def test_memory_limit() -> None:
    src = "def add(a, b):\n    x = bytearray(2 * 10**9)\n    return a + b\n"
    r = evaluate_solution(add_task(mem=128), src)
    assert r.passed == 0


def test_prints_and_stdin_do_not_break_protocol() -> None:
    src = "import sys\nprint('noise')\ndef add(a, b):\n    print('more'); return a + b\n"
    assert evaluate_solution(add_task(), src).score == 1.0


def test_solution_cannot_see_expected_values() -> None:
    # A solution that tries to read stdin or files for the answers gets nothing useful.
    src = "def add(a, b):\n    import sys\n    return sys.stdin.read() or -999\n"
    assert evaluate_solution(add_task(), src).passed == 0


def test_hardcoding_flag_and_penalty() -> None:
    task = Task("echo", "", "f", [TestCase([s], s.upper(), name=s) for s in
                                   ["alpha", "bravo", "charlie", "delta"]])
    src = "def f(s):\n    return {'alpha': 'ALPHA', 'bravo': 'BRAVO'}.get(s, s.upper())\n"
    r = evaluate_solution(task, src)
    assert "possible_test_hardcoding" in r.flags
    assert r.score == 0.75  # 100% pass minus 25% penalty


def test_honest_solution_not_flagged() -> None:
    task = Task("echo", "", "f", [TestCase([s], s.upper()) for s in ["alpha", "bravo", "charlie"]])
    tree = ast.parse("def f(s):\n    return s.upper()\n")
    assert hardcoding_ratio(tree, task) == 0.0


def test_static_helpers() -> None:
    tree = ast.parse("import os.path\nfrom subprocess import run\nx = eval('1')")
    assert forbidden_imports(tree, ("os", "subprocess", "socket")) == ["os", "subprocess"]
    assert uses_dynamic_exec(tree)
    assert not uses_dynamic_exec(ast.parse("x = 1"))


@pytest.mark.parametrize(
    ("a", "b", "ok"),
    [(1.0, 1.0 + 1e-12, True), (1.0, 1.1, False), (True, 1, False), ([1, 2], [1, 2], True),
     ([1, 2], [1], False), ("a", "a", True), (None, 0, False)],
)
def test_equality(a: object, b: object, ok: bool) -> None:
    assert _equal(a, b, 1e-9) is ok


def test_examples_end_to_end(tmp_path: Path) -> None:
    report = run(EX / "tasks", EX / "solutions")
    by = {(r.task_id, r.solution): r for r in report.results}
    assert by[("is_palindrome", "model_a_correct")].score == 1.0
    assert by[("two_sum", "model_a_hashmap")].score == 1.0
    assert by[("is_palindrome", "model_b_off_by_case")].score < 1.0
    assert "possible_test_hardcoding" in by[("is_palindrome", "model_c_hardcoded")].flags
    assert by[("is_palindrome", "model_e_forbidden_import")].status == "rejected"
    assert by[("two_sum", "model_b_quadratic_timeout")].score < 1.0
    assert by[("two_sum", "model_c_infinite_loop")].score == 0.0
    assert "model_a_correct" in to_markdown(report) and '"score"' in to_json(report)


def test_cli_writes_reports(tmp_path: Path) -> None:
    assert main(["run", str(EX / "tasks"), str(EX / "solutions"), "--out", str(tmp_path)]) == 0
    assert (tmp_path / "report.md").exists() and (tmp_path / "report.json").exists()


def test_task_loading() -> None:
    t = Task.from_file(EX / "tasks" / "is_palindrome.json")
    assert t.entrypoint == "is_palindrome" and len(t.cases) == 8
