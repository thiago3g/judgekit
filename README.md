# judgekit

[![CI](https://github.com/thiago3g/judgekit/actions/workflows/ci.yml/badge.svg)](https://github.com/thiago3g/judgekit/actions)

A small, dependency-free Python tool for **evaluating AI-generated code**. It runs candidate
solutions against hidden test cases in a sandboxed subprocess, scores them, flags suspicious
behaviour, and writes a Markdown/JSON report.

It exists because "does the code pass the tests?" is not enough when the author is a model: the
code may hang, crash, import things it shouldn't, or simply memorise the visible examples.

## What it catches

| Failure mode | Example in `examples/` | Result |
|---|---|---|
| Correct solution | `model_a_correct` | score 1.00 |
| Subtle bug (forgot to lowercase) | `model_b_off_by_case` | partial score, visible failure shown |
| Test hardcoding (lookup table of inputs) | `model_c_hardcoded` | passes most cases but flagged, score reduced |
| Syntax error | `model_d_syntax_error` | `syntax_error`, 0 |
| Forbidden import (`os`) | `model_e_forbidden_import` | rejected, **never executed** |
| Too slow (O(n²) on a large hidden case) | `model_b_quadratic_timeout` | fails the large case |
| Infinite loop | `model_c_infinite_loop` | per-case timeout, process contained |
| Runtime exceptions / memory blow-up | `model_d_raises`, `model_e_memory_hog` | per-case errors, evaluator keeps going |

## Quick start

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
judgekit run examples/tasks examples/solutions --out out
pytest -q
```

Layout: tasks are JSON files (`prompt`, `entrypoint`, `cases` with `args`/`expected`/`hidden`);
solutions live at `SOLUTIONS_DIR/<task_id>/<name>.py`, one file per candidate.

```json
{"id": "is_palindrome", "entrypoint": "is_palindrome",
 "prompt": "...", "timeout_s": 5,
 "cases": [{"args": ["racecar"], "expected": true, "hidden": false, "name": "simple"}]}
```

## How scoring works

`score = pass_rate - 0.25 * number_of_flags`, floored at 0. Flags: `forbidden_import:*`,
`dynamic_exec`, `possible_test_hardcoding`. Status is reported separately. Expected values stay in
the parent process; the sandbox only ever sees call arguments. Details, trade-offs and limits are
in [docs/DESIGN.md](docs/DESIGN.md).

## Use as a library

```python
from judgekit import Task, evaluate_solution
from pathlib import Path

task = Task.from_file(Path("examples/tasks/two_sum.json"))
result = evaluate_solution(task, source_code, name="my_model")
print(result.score, result.flags, [c.detail for c in result.cases if not c.passed])
```

## Limitations (read before trusting it)

- Process-level isolation only; **not safe for hostile code**. Run it in a container with
  networking disabled for untrusted submissions.
- Python solutions only, JSON-serialisable inputs/outputs, POSIX systems (Linux/macOS/WSL).
- Hardcoding detection is a heuristic and produces flags for human review, not verdicts.
- The bundled example "model" solutions are hand-written to illustrate failure modes; they are not
  outputs from a real benchmark and the repo makes no claims about any specific model.

## Development

`ruff check .`, `mypy` (strict), and `pytest` run in GitHub Actions on Python 3.10, 3.12 and 3.13.

## License

MIT
