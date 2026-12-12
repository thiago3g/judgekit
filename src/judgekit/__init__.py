"""judgekit: evaluate AI-generated Python code against hidden tests."""

from .models import CaseResult, Report, SolutionResult, Task, TestCase
from .scoring import evaluate_solution

__all__ = [
    "CaseResult",
    "Report",
    "SolutionResult",
    "Task",
    "TestCase",
    "evaluate_solution",
]
__version__ = "0.1.0"
