"""grader-check: does an automatic grader accept right answers and refuse wrong ones?"""

from .cases import CASES, REFERENCES, TOL, Case, Reference, cases_for
from .check import Result, check, table, write
from .choices import Finding, Question, contradictions
from .steps import Step, off, steps
from .units import Verdict, grade, parse_quantity

__all__ = ["CASES", "Case", "Finding", "Question", "REFERENCES", "Reference", "Result", "Step", "TOL", "Verdict", "cases_for", "check", "contradictions", "grade", "off", "parse_quantity",
           "steps", "table", "write"]
__version__ = "0.4.0"
