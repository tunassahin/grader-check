"""Does a multiple-choice test contradict itself? No knowledge of the subject is needed for any of this.

    contradictions([Question("The torque is", ("88 N·m", "88 kN·m", "88 N·m"), 0)])

    twice      two options say the same; "marked" if the right one is among them, because then a model can
               pick the right words and lose the point
    conflict   the same question is there twice, and each time another option is marked right although
               the first one is on offer too
    date       a range or a fraction that a spreadsheet turned into a date: 3-Jan next to 5-10
    key        the marked option doesn't exist or is empty, or the key can't be read
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

from .units import one_unit


@dataclass(frozen=True)
class Question:
    text: str
    options: tuple
    key: int | None              # position of the right option, from 0; None if it can't be read


@dataclass(frozen=True)
class Finding:
    kind: str                    # "twice", "conflict", "date" or "key"
    rows: tuple                  # row numbers, from 0
    note: str
    marked: bool = False         # "twice": the right option is one of the two
    also: tuple = ()             # "conflict": the other rows with one of these two answers


_MONTH = "(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)"
_DATE = re.compile(rf"\d{{1,2}}[-/]{_MONTH}|{_MONTH}[-/]\d{{2}}", re.I)
_RANGE = re.compile(r"[<>~]?\s*\d+(?:\.\d+)?\s*(?:[-–/:]\s*\d+(?:\.\d+)?)?\s*%?")


def _option(s: str) -> str:
    """Spaces and a full stop at the end don't make another option. Capitals do: mV isn't MV."""
    return re.sub(r"\s+", " ", str(s)).strip().rstrip(".").rstrip()


def _options(options: tuple) -> list[str]:
    """The options without their labels: "(A) 5", "(B) 6" or "A. 5", "B. 6"."""
    texts = [str(o).strip() for o in options]
    labels = [re.match(r"\(?([A-Z])\s*[).:、．]", t) for t in texts]
    if len(texts) > 1 and all(labels) and sorted(m[1] for m in labels) == [chr(65 + i) for i in range(len(texts))]:
        texts = [t[m.end():] for t, m in zip(texts, labels)]
    return [_option(t) for t in texts]


def _low(s: str) -> str:
    """Without capitals. İ becomes i, not i and a dot on its own."""
    return s.casefold().replace("i\u0307", "i")


def _fold(word: str) -> str:
    """Capitals don't make another question, unless they make another unit: mV and MV, mW and MW. Maße and Masse are two words."""
    small, large = one_unit("m" + word[1:]), one_unit("M" + word[1:])
    return word if len(word) > 1 and word[0] in "mM" and small and large and small != large else "ß".join(map(_low, re.split("[ßẞ]", word)))


def _question(s: str) -> str:
    s = re.sub(r"\s+", " ", str(s)).strip().rstrip(" :.?-–_…")
    return "".join(_dots(w, _fold(w)) if w[0].isalpha() else w for w in re.findall(r"[^\W\d_]+|[\W\d_]+", s.replace("İ", "i")))


def _dots(word: str, low: str) -> str:
    """A capital I stays one: it can be the capital of i or, in Turkish, of ı."""
    return "".join("I" if w == "I" else x for w, x in zip(word, low)) if len(word) == len(low) else low


def _groups(texts: list[str]) -> list[list[int]]:
    """The positions of texts that say the same. IŞIK is ışık and INCH is inch, but sınır isn't sinir."""
    found = defaultdict(list)                                  # without the difference between I, ı and i
    for i, t in enumerate(texts):
        groups = found[re.sub("[Iı]", "i", t)]
        for g in groups:
            if len(g[0]) == len(t) and all(a == b or "I" in (a, b) for a, b in zip(g[0], t)):
                if "I" in g[0]:
                    g[0] = "".join(b if a == "I" else a for a, b in zip(g[0], t))
                g[1].append(i)
                break
        else:
            groups.append([t, [i]])
    return [rows for groups in found.values() for _, rows in groups]


def _differ(a_options: list, a: str, b_options: list, b: str) -> bool:
    """Another option is marked, and each question offers what the other one calls right."""
    if _low(a) == _low(b):                           # mV and MV, but not Yes and yes
        return a != b and a in b_options and b in a_options
    low = [[_low(o) for o in x] for x in (a_options, b_options)]
    return _low(a) in low[1] and _low(b) in low[0]


def contradictions(questions: list[Question]) -> list[Finding]:
    out, usable = [], []
    for i, q in enumerate(questions):
        options = _options(q.options)
        if q.key is None:
            out.append(Finding("key", (i,), "it can't be read"))
        elif not 0 <= q.key < len(options):
            out.append(Finding("key", (i,), "the marked option doesn't exist"))
        elif not options[q.key]:
            out.append(Finding("key", (i,), "the marked option is empty"))
        else:
            usable.append((_question(q.text), i, options, options[q.key]))
        for o in dict.fromkeys(options):
            if o and options.count(o) > 1:
                right = q.key is not None and 0 <= q.key < len(options) and options[q.key] == o
                out.append(Finding("twice", (i,), f"{options.count(o)} × {o[:80]!r}" + (", marked right" if right else ""), right))
        dates = [o for o in options if _DATE.fullmatch(o)]
        if dates and all(_DATE.fullmatch(o) or _RANGE.fullmatch(o) for o in options if o) or len(dates) > 1:
            out.append(Finding("date", (i,), ", ".join(dates)))
    usable = [u for u in usable if u[0]]
    for group in _groups([u[0] for u in usable]):
        first, copies = {}, defaultdict(list)                  # rows with the same options and the same key count once
        for _, i, options, a in (usable[k] for k in group):
            first.setdefault((tuple(options), a), i)
            copies[first[tuple(options), a]].append(i)
        marked = defaultdict(list)
        for (options, a), i in first.items():
            marked[_low(a)].append((i, options, a))
        for (options, a), i in first.items():
            for o in dict.fromkeys(map(_low, options)):
                for j, b_options, b in marked.get(o, ()):
                    if j > i and _differ(options, a, b_options, b):
                        out.append(Finding("conflict", (i, j), f"{a[:80]!r} or {b[:80]!r}", also=tuple(sorted(copies[i][1:] + copies[j][1:]))))
    return sorted(out, key=lambda f: (f.rows, f.kind))


def read_key(value, options: tuple, first: int = 0) -> int | None:
    """The key as a letter ("C", "(c)"), a number counted from `first`, or the text of the option. A letter or a number
    that no option has as its place, but one has as its text, is the text: 20 with the options 10 and 20."""
    if isinstance(value, (list, tuple)) and len(value) == 1:
        value = value[0]
    s = str(value if value is not None else "").strip()
    texts = [str(o).strip() for o in options]
    if m := re.fullmatch(r"\(?([A-Za-z])\)?\.?", s):
        place = ord(m[1].upper()) - 65
    elif s in texts and not re.fullmatch(r"\d+", s):
        return texts.index(s)
    elif re.fullmatch(r"\d+(?:\.0)?", s):
        place = int(s.split(".")[0].lstrip("0")[:12] or 0) - first
    else:
        return None
    return texts.index(s) if not 0 <= place < len(texts) and s in texts else place
