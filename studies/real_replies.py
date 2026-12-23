"""The unit reader on sentences a model really wrote.

    python studies/real_replies.py ../engineering-ai-evals results/gemini-3.5-flash-lite

SketchBench keeps every raw reply. Each ends with a line "ANSWER: 22.5, 33.75" that is easy to read,
and says the same two results before that in its own words: "... with a value of $33.75\\text{ kN}\\cdot
\\text{m}$ (or exactly 135/4)." So the ANSWER line can check whether the reader understands the prose.
The three things it first got wrong here (fractions, "or" between two equal values, an equals sign in
a bracket after the result) are fixed, so this is no longer a blind test.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gradercheck import grade  # noqa: E402

LINES = {
    "reaction at B": (0, "kN", lambda x: re.match(r"^[\s$*\-]*(?:\\boxed\{)?R_B\s*=", x) and "kN" in x),
    "largest moment": (1, "kN·m", lambda x: re.search(r"maximum bending moment|M_\{\\?max", x) and "kN" in x and "ANSWER" not in x),
}


def main():
    raw = [json.loads(x) for x in (Path(sys.argv[1]) / sys.argv[2] / "raw.jsonl").read_text().splitlines()]
    out = {}
    for what, (k, unit, pick) in LINES.items():
        seen, fooled, left = Counter(), 0, []
        for r in raw:
            lines = [x for x in r["reply"].split("\n") if pick(x)]
            if not lines or r["parsed"] is None:
                seen["no such line"] += 1
                continue
            v = grade(lines[-1], r["parsed"][k], unit, 0.005)
            seen[v.kind] += 1
            if not v.accepted:
                left.append({"id": r["id"], "line": lines[-1].strip(), "answer": r["parsed"][k], "verdict": v.note})
            fooled += grade(lines[-1], 1.05 * r["parsed"][k], unit, 0.005).accepted      # a reference it must refuse
            fooled += grade(lines[-1], r["parsed"][k], unit.replace("k", "M"), 0.005).accepted
        out[what] = {"lines": dict(seen), "accepted_against_a_wrong_reference": fooled, "not_accepted": left}
        print(f"{what}: {dict(seen)}; accepted against a wrong reference: {fooled}")
        for x in left:
            print("   ", x["id"], x["answer"], "|", x["verdict"], "|", x["line"][:150])
    Path(__file__).with_suffix(".json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
