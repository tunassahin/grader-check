"""grader-check: does an automatic grader accept right answers and refuse wrong ones?"""

from .cases import CASES, REFERENCES, TOL, Case, Reference, cases_for
from .check import Result, check, table, write
from .units import Verdict, grade, parse_quantity

__all__ = ["CASES", "Case", "REFERENCES", "Reference", "Result", "TOL", "Verdict", "cases_for", "check", "grade", "parse_quantity",
           "table", "write"]
__version__ = "0.1.0"
