"""Command line, also as python -m gradercheck:

    grader-check                                   the built-in graders
    grader-check my_grader.py                      a file with  grade(reply, number, unit) -> bool
    grader-check my_grader.py --wrap "ANSWER: {answer}" --mistakes 10
"""

from __future__ import annotations

import argparse
import importlib.util
import sys

from .check import SENTENCE, check, table
from .graders import BUILT_IN


def load(path: str):
    spec = importlib.util.spec_from_file_location("the_grader", path)
    if spec is None:
        raise ValueError(f"{path} is not a Python file")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "grade", None)):
        raise ValueError(f"{path} has no function grade(reply, number, unit)")
    return module.grade


def main(argv: list[str] | None = None) -> int:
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
