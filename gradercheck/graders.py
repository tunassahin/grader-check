"""Three graders that people write in five minutes, and the one from units.py.

A grader is any function  grade(reply, number, unit) -> bool,  with the reference number as text.
"""

from __future__ import annotations

import re

from . import units
from .cases import TOL


def contains(reply: str, number: str, unit: str) -> bool:
    """Is the reference number somewhere in the reply?"""
    return number in reply


def last_number(reply: str, number: str, unit: str) -> bool:
    """The last number in the reply, within the tolerance."""
    found = re.findall(r"-?\d+(?:\.\d+)?", reply.replace(",", ""))
    return bool(found) and abs(float(found[-1]) / float(number) - 1) <= TOL


def last_number_with_exponent(reply: str, number: str, unit: str) -> bool:
    """The same, but it knows 4.2e3 and 4.2 × 10^3."""
    s = re.sub(r"\s*(?:×|\\times|\*)\s*10\^?\{?([-⁻]?[\d⁰¹²³⁴⁵⁶⁷⁸⁹]+)\}?", lambda m: "e" + m[1].translate(units._SUPER), reply)
    found = re.findall(r"-?\d+(?:\.\d+)?(?:e[-+]?\d+)?", s.replace(",", ""))
    return bool(found) and abs(float(found[-1]) / float(number) - 1) <= TOL


def with_units(reply: str, number: str, unit: str) -> bool:
    """units.grade: number, unit and doubt."""
    return units.grade(reply, float(number), unit, TOL).accepted


BUILT_IN = {"contains the number": contains, "last number, ±2 %": last_number,
            "last number, knows powers of ten": last_number_with_exponent, "units.py": with_units}
