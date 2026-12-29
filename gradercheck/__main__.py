"""Command line, also as python -m gradercheck:

    grader-check                                   the built-in graders
    grader-check my_grader.py                      a file with  grade(reply, number, unit) -> bool
    grader-check my_grader.py --wrap "ANSWER: {answer}" --mistakes 10
    grader-check steps key.jsonl --field answer    do the calculations in worked solutions add up?
    grader-check choices test.csv --question q --options a,b,c,d --key answer
                                                   does a multiple-choice test contradict itself?
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import re
import sys
from pathlib import Path

from .check import SENTENCE, check, table
from .choices import Question, contradictions, read_key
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


def rows_of(path: str) -> list[dict]:
    """The rows of a .jsonl, .json (a list) or .csv file."""
    file = Path(path)
    kind = file.suffix.lower()
    if kind == ".csv":
        csv.field_size_limit(2**31 - 1)
        with file.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
    elif kind == ".jsonl":
        rows = [json.loads(line) for line in file.read_text(encoding="utf-8").split("\n") if line.strip()]
    elif kind == ".json":
        rows = json.loads(file.read_text(encoding="utf-8"))
    else:
        raise ValueError(f"{path} is not a .jsonl, .json or .csv file")
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError(f"{path} is not a list of rows")
    return rows


def solutions(path: str, field: str | None) -> list[tuple[str, str]]:
    """(where, text) for every worked solution: .jsonl, .json with a list, .csv, or one solution as plain text."""
    file = Path(path)
    if file.suffix.lower() not in (".jsonl", ".json", ".csv"):
        return [(file.name, file.read_text(encoding="utf-8"))]
    if not field:
        raise ValueError("--field is needed: the name of the column with the worked solution")
    rows = rows_of(path)
    if not any(field in r for r in rows):
        raise ValueError(f"no row has a field {field!r}")
    return [(f"row {i}", str(r.get(field) or "")) for i, r in enumerate(rows)]


def letters_of(names) -> list[str]:
    """The letters that the options go by, if they do: A, B, C or option_a, option_b."""
    found = [re.fullmatch(r"(?:.*[ _.-])?([A-Za-z])", str(n).strip()) for n in names]
    letters = [m[1].upper() for m in found if m]
    return letters if len(letters) == len(found) == len(set(letters)) else []


def key_of(value, options: tuple, letters: list[str], first: int) -> int | None:
    """read_key, but a letter means the option with that name, wherever its column stands."""
    if letters and (m := re.fullmatch(r"\(?([A-Za-z])\)?\.?", str(value).strip())):
        if m[1].upper() in letters:
            return letters.index(m[1].upper())
        texts = [o.strip() for o in options]
        return texts.index(str(value).strip()) if str(value).strip() in texts else -1
    return read_key(value, options, first)


def questions_of(path: str, text: str, options: str, key: str, first: int) -> list[Question]:
    rows, texts, names = rows_of(path), text.split(","), options.split(",")
    for name in (*texts, *names, key):
        if not any(name in r for r in rows):
            raise ValueError(f"no row has a field {name!r}")
    out = []
    for r in rows:
        o = r.get(names[0]) if len(names) == 1 else [r.get(n) for n in names]
        letters = letters_of(names) if len(names) > 1 else []
        if isinstance(o, dict) and isinstance(o.get("text"), list):             # {"label": ["A", "B"], "text": [...]}
            letters, o = letters_of(o["label"]) if isinstance(o.get("label"), list) else [], o["text"]
        elif isinstance(o, dict):
            letters, o = letters_of(o), o.values()
        o = tuple("" if x is None else str(x) for x in o or ())
        out.append(Question("\n".join(str(r.get(t) or "") for t in texts), o, key_of(r.get(key), o, letters, first)))
    return out


def check_choices(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="grader-check choices", description="Does a multiple-choice test contradict itself? Finds options that are "
                                "there twice, the same question with different answers, ranges that a spreadsheet turned into dates, and keys that "
                                "point nowhere. Rows are counted from 0.")
    p.add_argument("file", help=".jsonl, .json or .csv")
    p.add_argument("--question", required=True, help="the column with the question; several, if a passage belongs to it: passage,question")
    p.add_argument("--options", required=True, help="the columns with the options (a,b,c,d), or one column that holds a list")
    p.add_argument("--key", required=True, help="the column with the right answer: a letter, a number or the text of the option")
    p.add_argument("--first", type=int, default=0, choices=(0, 1), help="the number of the first option, if the key is a number (default 0)")
    p.add_argument("--show", type=int, default=20, metavar="N", help="print at most N findings of each kind (default 20)")
    p.add_argument("--strict", action="store_true", help="exit with 1 if a right option is there twice, two keys conflict or a key points nowhere")
    a = p.parse_args(argv)
    try:
        questions = questions_of(a.file, a.question, a.options, a.key, a.first)
    except (OSError, ValueError) as e:
        p.error(str(e))
    found = contradictions(questions)
    say = {"twice": "the same option twice", "conflict": "same question, other answer", "date": "a range turned into a date?", "key": "key"}
    for k in say:
        for f in [f for f in found if f.kind == k][:a.show]:
            print(f"row {' and '.join(map(str, f.rows))}: {say[f.kind]}: {f.note}")
        if (rest := sum(f.kind == k for f in found) - a.show) > 0:
            print(f"... and {rest} more: {say[k]}")
    n = {k: sum(f.kind == k for f in found) for k in say}
    marked = len({f.rows for f in found if f.marked})
    print(f"{len(questions)} questions: {len({f.rows for f in found if f.kind == 'twice'})} with an option twice (in {marked} it is the right one), "
          f"{n['conflict']} pairs with conflicting keys, {n['date']} with a date for a range, {n['key']} keys that can't be used")
    return 1 if a.strict and (marked or n["conflict"] or n["key"]) else 0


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
    if argv[:1] == ["choices"]:
        return check_choices(argv[1:])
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
