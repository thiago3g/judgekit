"""Data models shared across judgekit."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class TestCase:
    """One call of the entrypoint. ``expected`` never enters the sandbox."""

    __test__ = False  # keep pytest from collecting this as a test class

    args: list[Any]
    expected: Any
    hidden: bool = True
    name: str = ""


@dataclass(frozen=True)
class Task:
    id: str
    prompt: str
    entrypoint: str
    cases: list[TestCase]
    forbidden_imports: tuple[str, ...] = ("os", "subprocess", "socket", "shutil", "ctypes")
    timeout_s: float = 5.0
    memory_mb: int = 256
    float_tolerance: float = 1e-9

    @classmethod
    def from_file(cls, path: Path) -> Task:
        data = json.loads(path.read_text(encoding="utf-8"))
        cases = [
            TestCase(
                args=c["args"],
                expected=c["expected"],
                hidden=c.get("hidden", True),
                name=c.get("name", f"case{i}"),
            )
            for i, c in enumerate(data["cases"])
        ]
        return cls(
            id=data["id"],
            prompt=data["prompt"],
            entrypoint=data["entrypoint"],
            cases=cases,
            forbidden_imports=tuple(data.get("forbidden_imports", cls.forbidden_imports)),
            timeout_s=float(data.get("timeout_s", 5.0)),
            memory_mb=int(data.get("memory_mb", 256)),
            float_tolerance=float(data.get("float_tolerance", 1e-9)),
        )


@dataclass
class CaseResult:
    name: str
    passed: bool
    hidden: bool
    detail: str = ""


@dataclass
class SandboxOutcome:
    """Raw result of one sandboxed run."""

    status: str  # ok | timeout | crash | syntax_error | bad_output
    outputs: list[dict[str, Any]] = field(default_factory=list)
    stderr: str = ""
    duration_s: float = 0.0


@dataclass
class SolutionResult:
    task_id: str
    solution: str
    status: str
    cases: list[CaseResult]
    flags: list[str]
    score: float
    duration_s: float

    @property
    def passed(self) -> int:
        return sum(c.passed for c in self.cases)


@dataclass
class Report:
    results: list[SolutionResult]
