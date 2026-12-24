"""Published graders on the same replies.

    pip install -r studies/requirements.txt
    git clone https://github.com/mandyyyyii/scibench /tmp/scibench
    git -C /tmp/scibench checkout e14e0ca3d3db0f02928a18d435b9c3d15656a7c5
    python studies/third_party.py /tmp/scibench

These were made for maths and science questions where the unit is agreed on beforehand; math-verify
strips units on purpose. The question is only what happens if somebody uses them for that. Every grader sees the replies in
three layouts and is judged by the one that suits it best.
"""

from __future__ import annotations

import ast
import json
import math
import re
import sys
from importlib.metadata import version
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gradercheck import check  # noqa: E402
from gradercheck.graders import BUILT_IN  # noqa: E402

LAYOUTS = {"sentence": "The {of} is {answer}.", "boxed": "The {of} is $\\boxed{{answer}}$.",
           "last line": "The {of} follows from the given data.\n\n{answer}"}


def inspect_match(reply, number, unit):
    """inspect_ai.scorer.match(numeric=True), location "end", the default."""
    from inspect_ai.scorer._common import match_str
    return match_str(reply, number, location="end", numeric=True)[1]


def math_verify(reply, number, unit):
    """verify(parse(gold), parse(answer)) as in the README of math-verify."""
    from math_verify import parse, verify
    return verify(parse(f"${number}$"), parse(reply))


def gsm8k_flexible(reply, number, unit):
    """The "flexible-extract" filter and the exact match of gsm8k-cot.yaml in lm-evaluation-harness 0.4.13."""
    found = re.findall(r"(-?[$0-9.,]{2,})|(-?[0-9]+)", reply)
    last = next((x for x in found[-1] if x), "") if found else "[invalid]"
    clean = lambda s: re.sub(r"\.$", "", s.replace(",", "").replace("$", "")).lower()
    return clean(last) == clean(number)


def scibench(folder):
    """equiv() and the \\boxed reader of SciBench, taken from its files at the commit above (MIT licence)."""
    space = {"math": math, "re": re}
    for file, wanted in (("eval/post_process.py", None), ("eval/eval_zeroCot.py", {"equiv"})):
        tree = ast.parse(Path(folder, file).read_text())
        tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and (wanted is None or n.name in wanted)]
        exec(compile(tree, file, "exec"), space)

    def grade(reply, number, unit):
        out = space["parse_math_answer"](reply)
        return out is not None and space["equiv"](out, number, unit)
    return grade


def main():
    graders = {"lm-eval, gsm8k flexible-extract": gsm8k_flexible, "inspect-ai, match(numeric=True)": inspect_match,
               "math-verify": math_verify}
    if len(sys.argv) > 1:
        graders["SciBench, ±5 %"] = scibench(sys.argv[1])
    graders = {**{k: v for k, v in BUILT_IN.items() if k != "units.py"}, **graders, "units.py": BUILT_IN["units.py"]}
    out = {"versions": {p: version(p) for p in ("inspect-ai", "math-verify", "latex2sympy2_extended", "sympy")}, "graders": {}}
    print(f"{'':<36}{'layout':<11}{'as asked':>9}{'other unit':>12}{'wrong':>8}")
    for name, grade in graders.items():
        runs = {k: check(grade, wrap=w) for k, w in LAYOUTS.items()}
        best = max(runs, key=lambda k: runs[k].share("as asked") - runs[k].share("wrong"))
        r = runs[best]
        print(f"{name:<36}{best:<11}" + "".join(f"{100 * r.share(g):>{w}.0f}" for g, w in (("as asked", 9), ("other unit", 12), ("wrong", 8))))
        out["graders"][name] = {"layout": best, "errors": r.crashes,
                                "share": {g: round(r.share(g), 4) for g in ("as asked", "other unit", "wrong")},
                                "all_layouts": {k: [round(x.share(g), 4) for g in ("as asked", "other unit", "wrong")] for k, x in runs.items()},
                                "forms": [[g, f, r.accepted[g, f], n] for (g, f), n in r.total.items()]}
    Path(__file__).with_suffix(".json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
