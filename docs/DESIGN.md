# Design note

## Goal
Given a task (prompt + test cases) and several AI-written candidate solutions, produce a
trustworthy, explainable score for each, without letting a bad solution hang, crash or cheat the
evaluator.

## Pipeline
1. **Static pass** (`static.py`): parse the AST. Flag forbidden imports (`os`, `subprocess`, ...),
   dynamic execution (`eval`/`exec`), and *possible test hardcoding* (the source embeds the
   test inputs as literals). Code with forbidden imports is rejected and never executed.
2. **Sandboxed run** (`sandbox.py`, `_harness.py`): the solution runs in a child process in a fresh
   temp dir with `python -I`, a scrubbed environment, rlimits (address space, CPU, file size,
   process count), a new session and a wall-clock timeout. A per-case `SIGALRM` timer isolates
   infinite loops to one case.
3. **Scoring** (`scoring.py`): expected values are compared in the *parent*. Score = pass rate,
   minus 0.25 per flag, floored at 0. Status (`ok`, `syntax_error`, `import_error`, `rejected`,
   `timeout`, `crash`) is reported separately from the score.
4. **Report** (`report.py`): Markdown for people, JSON for pipelines. Hidden-case failures show
   only "wrong answer" so reports can be shared with model authors without leaking the test set.

## Decisions
- **Expected values never enter the sandbox.** The child only receives call arguments and returns
  raw values, so a solution cannot read the answers from stdin, files or memory.
- **Nonce-framed result channel.** The harness prints its result as `<nonce> <json>`; the nonce is
  read from stdin before the solution is imported and deleted from the request dict. Solution
  `print()` output goes to a throwaway buffer, so stray prints cannot corrupt the protocol.
- **Penalties are explicit and small.** A flag is evidence, not proof (a legitimate solution might
  contain a lookup table), so it reduces the score rather than zeroing it, and every flag is
  listed in the report for a human to review.
- **Zero dependencies at runtime.** Standard library only, to keep it easy to audit.

## Threat model and limits (honest version)
- This is **process-level isolation, not a security boundary**. Hostile code could still try
  network access, reading world-readable files, or exploiting the interpreter. For adversarial
  code run judgekit inside a container/VM with no network (e.g. `docker run --network none`).
- The nonce is not a hard guarantee: a determined solution could inspect process state. It stops
  accidental protocol corruption and naive spoofing.
- Hardcoding detection is a heuristic over literal inputs; it will miss obfuscated tables and may
  flag legitimate constants. Results are flags for review.
- POSIX only (uses `resource`, `setsid`, `SIGALRM`).
- Python solutions with JSON-serialisable inputs and outputs only.

## Possible extensions
Java/other-language runners behind the same `SandboxOutcome` interface, property-based checks,
LLM-as-judge for code quality (kept separate from the deterministic correctness score), a
container backend, and rubric weights per task.
