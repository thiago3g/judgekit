"""Process-level sandbox for running untrusted solutions (POSIX only).

Isolation: fresh temp dir, ``python -I``, scrubbed environment, CPU/memory/file/process
rlimits, wall-clock timeout, new session. It is NOT a security boundary against hostile
code; see docs/DESIGN.md for the threat model.
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .models import SandboxOutcome, Task

_HARNESS = Path(__file__).with_name("_harness.py")
_STDERR_LIMIT = 2000


def _limits(memory_mb: int, cpu_s: int) -> None:  # runs in the child before exec
    import resource

    os.setsid()
    mem = memory_mb * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_s, cpu_s + 1))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run_in_sandbox(task: Task, source: str) -> SandboxOutcome:
    """Run ``source`` against the task's call arguments and return raw outputs."""
    workdir = Path(tempfile.mkdtemp(prefix="judgekit-"))
    try:
        (workdir / "solution.py").write_text(source, encoding="utf-8")
        shutil.copy(_HARNESS, workdir / "harness.py")
        nonce = secrets.token_hex(16)
        n = max(len(task.cases), 1)
        per_case = max(task.timeout_s / n, 0.05)
        request = json.dumps(
            {
                "nonce": nonce,
                "entrypoint": task.entrypoint,
                "calls": [c.args for c in task.cases],
                "case_timeout": per_case,
            }
        )
        env = {"PATH": "/usr/bin:/bin", "PYTHONHASHSEED": "0", "HOME": str(workdir)}
        start = time.monotonic()
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "harness.py"],
                input=request + "\n",
                capture_output=True,
                text=True,
                cwd=workdir,
                env=env,
                timeout=task.timeout_s + 2.0,
                preexec_fn=lambda: _limits(task.memory_mb, int(task.timeout_s) + 2),
            )
        except subprocess.TimeoutExpired:
            return SandboxOutcome("timeout", duration_s=time.monotonic() - start)
        duration = time.monotonic() - start
        stderr = proc.stderr[-_STDERR_LIMIT:]
        for line in proc.stdout.splitlines():
            if line.startswith(nonce + " "):
                payload = json.loads(line[len(nonce) + 1 :])
                fatal = payload.get("fatal")
                if fatal:
                    return SandboxOutcome(fatal, stderr=payload.get("error", stderr),
                                          duration_s=duration)
                return SandboxOutcome("ok", payload["outputs"], stderr, duration)
        status = "crash" if proc.returncode != 0 else "bad_output"
        return SandboxOutcome(status, stderr=stderr, duration_s=duration)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
