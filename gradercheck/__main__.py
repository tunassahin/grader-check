"""Command line, also as python -m gradercheck:

    grader-check                                   the built-in graders
    grader-check my_grader.py                      a file with  grade(reply, number, unit) -> bool
    grader-check my_grader.py --wrap "ANSWER: {answer}" --mistakes 10
    grader-check steps key.jsonl --field answer    do the calculations in worked solutions add up?
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import sys
from pathlib import Path

from .check import SENTENCE, check, table
from .graders import BUILT_IN
from .steps import TOL, steps


def load(path: str):
    spec = importlib.util.spec_from_file_location("the_grader", path)
    if spec is None:
        raise ValueError(f"{path} is not a Python file")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "grade", None)):
        raise ValueError(f"{path} has no function grade(reply, number, unit)")
    return module.grade


def solutions(path: str, field: str | None) -> list[tuple[str, str]]:
    """(where, text) for every worked solution: .jsonl, .json with a list, .csv, or one solution as plain text."""
    file = Path(path)
    kind = file.suffix.lower()
    if kind not in (".jsonl", ".json", ".csv"):
        return [(file.name, file.read_text(encoding="utf-8"))]
    if not field:
        raise ValueError("--field is needed: the name of the column with the worked solution")
    if kind == ".csv":
        csv.field_size_limit(2**31 - 1)
        with file.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
    elif kind == ".jsonl":
        rows = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]
    else:
        rows = json.loads(file.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError(f"{path} is not a list of rows")
    if not any(field in r for r in rows):
        raise ValueError(f"no row has a field {field!r}")
    return [(f"row {i}", str(r.get(field) or "")) for i, r in enumerate(rows)]


def check_steps(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="grader-check steps", description="Do the calculations written in worked solutions give the numbers "
                                "written after them? Rows are counted from 0.")
    p.add_argument("file", help=".jsonl, .json, .csv, or one solution as text")
    p.add_argument("--field", help="the column with the worked solution")
    p.add_argument("--tol", type=float, default=TOL, help="allowed difference on top of the rounding (default %(default)s)")
    p.add_argument("--scale", action="store_true", help="also show steps that differ by a power of ten, 60, 3600 or 3.6")
    p.add_argument("--strict", action="store_true", help="exit with 1 if a step is off")
    a = p.parse_args(argv)
    try:
        texts = solutions(a.file, a.field)
    except (OSError, ValueError) as e:
        p.error(str(e))
    count = {"ok": 0, "off": 0, "scale": 0}
    for where, text in texts:
        for s in steps(text, a.tol):
            count[s.kind] += 1
            if s.kind == "off" or s.kind == "scale" and a.scale:
                print(f"{where}: {s.left} = {s.right}   gives {s.value:.6g}" + ("   (a change of units?)" if s.kind == "scale" else ""))
    print(f"{sum(count.values())} steps read in {len(texts)} solution{'s' * (len(texts) != 1)}: {count['ok']} add up, {count['off']} don't, "
          f"{count['scale']} differ by a power of ten or a factor of 60, 3600 or 3.6")
    return 1 if count["off"] and a.strict else 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["steps"]:
        return check_steps(argv[1:])
    p = argparse.ArgumentParser(prog="grader-check", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", nargs="?")
    p.add_argument("--wrap", default=SENTENCE, help="the reply around the answer; {answer} and {of} are filled in")
    p.add_argument("--mistakes", type=int, default=0, metavar="N", help="print N replies the grader got wrong")
    p.add_argument("--strict", action="store_true", help="exit with 1 if a wrong reply is accepted")
    a = p.parse_args(argv)
    if "{answer}" not in a.wrap:
        p.error("--wrap needs {answer} in it")
    try:
        graders = {a.file: load(a.file)} if a.file else BUILT_IN
    except (OSError, ValueError) as e:
        p.error(str(e))
    leaks = 0
    for name, grade in graders.items():
        r = check(grade, wrap=a.wrap)
        leaks += r.share("wrong") > 0
        print(f"\n=== {name} ===" + (f"  ({r.crashes} replies raised an error)" if r.crashes else ""))
        print(table(r))
        for c, reply in r.mistakes[:a.mistakes]:
            print(f"    {'refused' if c.right else 'accepted'}: {reply!r}   (reference {c.ref.text} {c.ref.unit})")
    return 1 if leaks and a.strict else 0


if __name__ == "__main__":
    sys.exit(main())
