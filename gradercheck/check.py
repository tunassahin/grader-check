"""Put a grader through all cases and count its two kinds of mistakes."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .cases import CASES, FORMS, Case

SENTENCE = "The {of} is {answer}."


def write(case: Case, wrap: str = SENTENCE) -> str:
    """The reply as the grader sees it."""
    answer = case.reply.strip("$") if "\\boxed" in wrap else case.reply
    return wrap.replace("{of}", case.ref.of).replace("{answer}", answer)


@dataclass
class Result:
    accepted: Counter = field(default_factory=Counter)       # (group, form) -> how many
    total: Counter = field(default_factory=Counter)
    mistakes: list = field(default_factory=list)             # (case, reply) the grader got wrong
    crashes: int = 0

    def share(self, group: str) -> float:
        """Share of the replies of a group that the grader accepted."""
        n = sum(v for (g, _), v in self.total.items() if g == group)
        return sum(v for (g, _), v in self.accepted.items() if g == group) / n


def check(grade, cases=CASES, wrap: str = SENTENCE) -> Result:
    """grade(reply, number, unit) -> bool. An exception counts as a refusal."""
    r = Result()
    for c in cases:
        reply, key = write(c, wrap), (c.group, c.form)
        try:
            ok = bool(grade(reply, c.ref.text, c.ref.unit))
        except Exception:
            ok, r.crashes = False, r.crashes + 1
        r.total[key] += 1
        r.accepted[key] += ok
        if ok != c.right:
            r.mistakes.append((c, reply))
    return r


def table(r: Result) -> str:
    out = []
    for group, title in (("as asked", "right, in the unit that was asked for"), ("other unit", "right, in another unit"),
                         ("wrong", "wrong")):
        out.append(f"\n{title}: accepted {100 * r.share(group):.0f} %")
        for g, form in FORMS:
            if g == group and (g, form) in r.total:
                n, k = r.total[g, form], r.accepted[g, form]
                flag = "" if (k == n if g != "wrong" else k == 0) else "   <--"
                out.append(f"  {form:<36}{k:>3} of {n}{flag}")
    return "\n".join(out)
