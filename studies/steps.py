"""How often is the step checker wrong itself? Worked solutions that somebody else wrote: GSM8K, 8,792 of them.

    git clone --depth 1 https://github.com/openai/grade-school-math
    python studies/steps.py grade-school-math/grade_school_math/data

1. Everything it calls "off" is listed, to be read one by one.
2. In every step that adds up, one digit of the result is changed. How many of these does it notice?
"""

import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from gradercheck.steps import steps  # noqa: E402

random.seed(26)
texts = []
for name in ("train", "test"):
    for line in (Path(sys.argv[1]) / f"{name}.jsonl").read_text(encoding="utf-8").splitlines():
        texts.append(re.sub(r"<<.*?>>", "", json.loads(line)["answer"]))       # the calculator marks repeat the step

count, flagged, planted, equals = Counter(), [], Counter(), 0
for i, text in enumerate(texts):
    equals += len(re.findall(r"(?<![<>])=", text))
    for s in steps(text):
        count[s.kind] += 1
        if s.kind != "ok":
            flagged.append({"row": i, "kind": s.kind, "step": f"{s.left} = {s.right}", "gives": round(s.value, 6)})
            continue
        m = re.match(r"\d[\d,]*(?:\.\d+)?", s.right)
        if not m:
            continue
        places = [k for k, c in enumerate(m[0]) if c.isdigit()]
        k = random.choice(places)
        new = random.choice([d for d in "0123456789" if d != m[0][k] and not (k == 0 and d == "0" and len(places) > 1)])
        wrong = m[0][:k] + new + m[0][k + 1:]
        got = [x.kind for x in steps(f"{s.left} = {wrong}")]
        off_by = abs(float(wrong.replace(",", "")) / (float(m[0].replace(",", "")) or 1) - 1)
        planted[("more than 2 %" if off_by > 0.02 else "less"), got[0] if got else "not read"] += 1

result = {"solutions": len(texts), "equals signs": equals, "steps": dict(count),
          "planted": {f"{a}, {b}": n for (a, b), n in sorted(planted.items())}, "flagged": flagged}
Path(__file__).with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print({k: v for k, v in result.items() if k != "flagged"})
for f in flagged:
    if f["kind"] == "off":
        print(f)
