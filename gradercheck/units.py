"""Read a quantity out of a reply and compare it with the reference, unit included.

    grade("The torque is 0.0427 kN·m.", 42.68, "N·m")   ->  right, written in another unit
    grade("T = 42.7 kN·m", 42.68, "N·m")                ->  wrong unit
    grade("42.7 or 85.4 N·m", 42.68, "N·m")             ->  unclear

There are three verdicts, not two. A reply with two different answers, a limit ("less than ..."), a unit
that nobody taught it (5 mOsm/kg) or a number that only fits in the other notation (1,234 for 1.234, or
1.250 for 1250) is "unclear": a person should look.

In Turkish, Italian, German and many other languages 1.250,5 is 1250.5. For replies in such a language:

    grade("Tork 1.250 N·m.", 1250, "N·m", decimal_comma=True)   ->  right

assets/js/calc-grader.js on tunasahin.com is a line-by-line port of this file.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace

# --- units ----------------------------------------------------------------------------

# An angle counts, so 25 Hz is not 25 rad/s. A temperature in °C or °F is not one in K either, but
# W/(m²·°C) is W/(m²·K): next to other units a degree is only a difference (see read_unit). Equivalents
# (Eq) and moles differ by the charge of the ion, and an IU is defined for each substance separately.
DIMS = ("m", "kg", "s", "A", "K", "mol", "rad", "degC", "degF", "Eq", "IU")


def _u(factor: float, **powers: float) -> tuple:
    return factor, tuple(float(powers.get(d, 0)) for d in DIMS)


UNITS = {
    "m": _u(1, m=1), "g": _u(1e-3, kg=1), "s": _u(1, s=1), "A": _u(1, A=1), "K": _u(1, K=1), "mol": _u(1, mol=1),
    "rad": _u(1, rad=1), "N": _u(1, kg=1, m=1, s=-2), "Pa": _u(1, kg=1, m=-1, s=-2), "J": _u(1, kg=1, m=2, s=-2),
    "W": _u(1, kg=1, m=2, s=-3), "Hz": _u(1, s=-1), "V": _u(1, kg=1, m=2, s=-3, A=-1), "L": _u(1e-3, m=3),
    "l": _u(1e-3, m=3), "bar": _u(1e5, kg=1, m=-1, s=-2),
    "Ω": _u(1, kg=1, m=2, s=-3, A=-2), "cal": _u(4.184, kg=1, m=2, s=-2),
    "Eq": _u(1, Eq=1), "IU": _u(1, IU=1),
}
PLAIN = {                                                  # these take no prefix
    "min": _u(60, s=1), "h": _u(3600, s=1), "t": _u(1000, kg=1), "deg": _u(math.pi / 180, rad=1),
    "°": _u(math.pi / 180, rad=1), "rev": _u(2 * math.pi, rad=1), "rpm": _u(2 * math.pi / 60, rad=1, s=-1),
    "%": _u(0.01), "‰": _u(0.001), "psi": _u(6894.757293168, kg=1, m=-1, s=-2), "lbf": _u(4.4482216152605, kg=1, m=1, s=-2),
    "inch": _u(0.0254, m=1), "ft": _u(0.3048, m=1), "lb": _u(0.45359237, kg=1), "kgf": _u(9.80665, kg=1, m=1, s=-2),
    "hp": _u(745.6998715822702, kg=1, m=2, s=-3), "atm": _u(101325, kg=1, m=-1, s=-2), "°C": _u(1, degC=1), "°F": _u(1, degF=1),
    "day": _u(86400, s=1), "meq": _u(1e-3, Eq=1), "mcg": _u(1e-9, kg=1), "cc": _u(1e-6, m=3), "mmHg": _u(133.322387415, kg=1, m=-1, s=-2),
}
PREFIX = {"p": 1e-12, "n": 1e-9, "µ": 1e-6, "u": 1e-6, "m": 1e-3, "c": 1e-2, "d": 1e-1, "k": 1e3, "M": 1e6, "G": 1e9, "T": 1e12}
WORDS = {"metre": "m", "meter": "m", "gram": "g", "second": "s", "newton": "N", "pascal": "Pa", "joule": "J", "watt": "W",
         "hertz": "Hz", "litre": "L", "liter": "L", "kelvin": "K", "radian": "rad", "degree": "deg", "minute": "min",
         "hour": "h", "tonne": "t", "percent": "%", "bar": "bar", "volt": "V", "ampere": "A", "inche": "inch", "ohm": "Ω", "pound": "lb",
         "sec": "s", "min": "min", "hr": "h", "day": "day", "mol": "mol", "mole": "mol"}
WORD_PREFIX = {"micro": 1e-6, "milli": 1e-3, "centi": 1e-2, "kilo": 1e3, "mega": 1e6, "giga": 1e9}


def _times(a: tuple, b: tuple, power: float = 1) -> tuple:
    return a[0] * b[0] ** power, tuple(x + power * y for x, y in zip(a[1], b[1]))


def one_unit(token: str) -> tuple | None:
    """A single symbol or word: mm, kPa, rpm, kilonewton."""
    if token in UNITS:
        return UNITS[token]
    if token in PLAIN:
        return PLAIN[token]
    if token[:1] in PREFIX and token[1:] in UNITS:
        f, d = UNITS[token[1:]]
        return PREFIX[token[0]] * f, d
    word, factor = token.lower(), 1.0
    for name, f in WORD_PREFIX.items():
        if word.startswith(name) and len(word) > len(name):
            word, factor = word[len(name):], f
            break
    word = word if word in WORDS else word.rstrip("s")
    if word in WORDS:
        f, d = one_unit(WORDS[word])
        return factor * f, d
    return None


def _symbol(token: str) -> list | None:
    """The token as one unit, or as units written together: Nm, kNm, Nmm, Pas."""
    if u := one_unit(token):
        return [u]
    for cut in range(1, len(token)):
        a, b = one_unit(token[:cut]), one_unit(token[cut:])
        if a and b and len(token) <= 5:
            return [a, b]
    return None


_TOKEN = re.compile(r"([·*/]|\bper\b)|([A-Za-zµΩ°%‰]+)(?:\^?([-+]?\d+(?:\.\d+)?)(?![\d.,]*\d))?")
_GROUP_POWER = re.compile(r"\^\(?([-+]?\d+)\)?")


MAX_POWER = 20             # no unit has a higher one; mm^9999 is a slip, not a unit


def read_unit(text: str) -> tuple[tuple | None, int]:
    """The unit at the start of the text and where it ends. Everything after a slash is below the line,
    up to the bracket that closes around it: (m/s)·s is a length."""
    unit, below, at, end, power_next = None, False, 0, 0, 1.0
    one, opened = (1.0, (0.0,) * len(DIMS)), []
    while at < len(text):
        while at < len(text) and text[at] in " []()":
            if text[at] in "([":
                opened.append((below, unit))
            elif text[at] in ")]" and opened:
                below, before = opened.pop()
                if unit and (p := _GROUP_POWER.match(text, at + 1)) and len(p[1]) < 4 and abs(int(p[1])) <= MAX_POWER:      # (m/s)^2
                    unit = _times(before or one, _times(unit, before or one, -1), int(p[1]))
                    at = end = p.end()
                    continue
            at += 1
        m = _TOKEN.match(text, at)
        if not m:
            break
        if m[1]:
            below = below or m[1] in ("/", "per")
        elif m[2].lower() in ("square", "cubic") and unit is None or m[2].lower() in ("square", "cubic") and below:
            power_next = 2.0 if m[2].lower() == "square" else 3.0
        elif m[2].lower() in ("squared", "cubed") and unit is not None:
            unit = _times(unit, last, 1 if m[2].lower() == "squared" else 2)
            end = m.end()
        else:
            parts = _symbol(m[2])
            if m[2] == "in" and re.match(r"\s*(?:[.,;)]|$)", text[m.end():]):      # 2 in. but not "2 in the ..."
                parts = [PLAIN["inch"]]
            if parts is None or m[3] and abs(float(m[3])) > MAX_POWER:
                break
            for k, p in enumerate(parts):
                power = (float(m[3]) if m[3] and k == len(parts) - 1 else 1.0) * power_next
                last = _times((1.0, (0.0,) * len(DIMS)), p, -power if below else power)
                unit = _times(unit or (1.0, (0.0,) * len(DIMS)), last)
            power_next, end = 1.0, m.end()
        at = m.end()
    if unit and any((*unit[1][:7], *unit[1][9:])):                            # W/(m²·°C) and W/(m²·°F)
        f, d = unit
        unit = f * (5 / 9) ** d[8], (*d[:4], d[4] + d[7] + d[8], *d[5:7], 0.0, 0.0, *d[9:])
    return unit, end


def parse_unit(text: str) -> tuple:
    unit, end = read_unit(tidy(text))
    if unit is None or tidy(text)[end:].strip(" ])"):
        raise ValueError(f"I don't know the unit {text!r}")
    return unit


# --- numbers --------------------------------------------------------------------------

_SUPER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_NUMBER = re.compile(
    r"(?<![\w.,])([-+]?)\s?(\d{1,3}(?:\.\d{3})+,\d+|\d{1,3}(?:\.\d{3}){2,}(?!\.?\d)|\d{1,3}(?:,\d{3})+(?:\.\d+)?(?!\d)|\d{1,3}(?: \d{3})+(?:[.,]\d+)?(?!\d)|\d+[.,]\d+|\d+\.?|\.\d+)"
    r"(?:[eE]([-+]?\d+)|\s*×\s*10\^\(?([-+]?\d+)\)?)?")
_DOTTED = re.compile(r"[1-9]\d{0,2}\.\d{3}")                                                # 1.250, in many languages 1250
_POWER = re.compile(r"\^\(?([-+]?\d{1,3})\)?(?!\d)")


def tidy(text: str) -> str:
    """LaTeX, Markdown and typographic characters down to plain ones."""
    s = text.replace("{,}", ",")                               # 87{,}97 and 1{,}250 in LaTeX
    s = re.sub(r"\\(?:text|mathrm|textbf|mathbf|operatorname|mbox|rm)\s*\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\[,;:! ]|~|\\quad|\\left|\\right|[\u00a0\u2009\u202f]", " ", s)
    for a, b in (("\\cdot", "·"), ("\\times", "×"), ("\\approx", "≈"), ("\\pm", "±"), ("\\degree", "°"), ("^\\circ", "°"), ("^{\\circ}", "°"), ("° C", "°C"), ("° F", "°F"), ("\\Omega", "Ω"), ("\\mu ", "µ"),
                 ("\\%", "%"), ("⋅", "·"), ("•", "·"), ("∙", "·"), ("μ", "µ"), ("\u2212", "-"), ("**", ""), ("`", ""), ("$", ""), ("\\(", ""), ("\\)", "")):
        s = s.replace(a, b)
    s = re.sub(r"\\[dt]?frac\s*\{([\d.]+)\}\s*\{([\d.]+)\}", r"\1/\2", s)
    s = re.sub(r"\^\s*\{\s*([^{}]*?)\s*\}", r"^\1", s)
    s = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+", lambda m: "^" + m[0].translate(_SUPER), s)
    s = re.sub(r"(?<=\d)\s*\^\s*(?=[-+(]*\d)", "^", s)          # 10 ^ 3
    s = re.sub(r"(?<=\d)\s*(?:x|\*|·)\s*(?=10\s*\^)", " × ", s)
    s = re.sub(r"\\ ", " ", s)
    s = re.sub(r"(?<=[A-Za-z])-(?=[A-Za-z])", "·", s)          # newton-metres, N-m
    return re.sub(r"[ \t]+", " ", s)


def values(sign: str, digits: str, exponent: str | None, decimal_comma: bool = False) -> list[float]:
    """The number. "1,234" gives two, first as thousands and then with a decimal comma. With decimal_comma
    it is the other way round, and "1.234" gives two as well, unless a power of ten follows."""
    if re.fullmatch(r"\d{1,3}(\.\d{3})+,\d+|\d{1,3}(\.\d{3}){2,}", digits):
        read = [digits.replace(".", "").replace(",", ".")]
    elif re.fullmatch(r"\d{1,3},\d{3}", digits):
        point, whole = digits.replace(",", "."), digits.replace(",", "")
        if digits.startswith("0") or decimal_comma and exponent:
            read = [point]
        else:
            read = [point, whole] if decimal_comma else [whole, point]
    elif decimal_comma and not exponent and _DOTTED.fullmatch(digits):
        read = [digits.replace(".", ""), digits]
    elif re.fullmatch(r"[\d ]+,\d+", digits):                    # 12,5 and 1 234,5
        read = [digits.replace(" ", "").replace(",", ".")]
    else:
        read = [digits.replace(",", "").replace(" ", "")]
    try:
        power = 10.0 ** int(exponent) if exponent else 1.0
    except (OverflowError, ValueError):                        # 10^99999, or an exponent of thousands of digits
        power = 0.0 if exponent.startswith("-") else math.inf
    return [(-1 if sign == "-" else 1) * float(r) * power for r in read]


def _number(m: re.Match, text: str, decimal_comma: bool = False) -> tuple[list[float], int]:
    """What the match says and where it ends, a power such as 10^3 included."""
    read, stop = values(m[1], m[2], m[3] or m[4], decimal_comma), m.end()
    if not (m[3] or m[4]) and (p := _POWER.match(text, stop)):
        try:
            read = [math.copysign(abs(v) ** int(p[1]), v) for v in read]
        except (OverflowError, ZeroDivisionError):
            read = [math.inf]
        stop = p.end()
    return read, stop


# --- the reply ------------------------------------------------------------------------

_MARK = re.compile(r"answer\s*(?:is|:|=)?\s*:?", re.I)
_JOIN = re.compile(r"\s*(?:or|and|to|-|–|,|±)\s*$", re.I)
_BELOW = re.compile(r"\s?/\s?(\d+(?:\.\d+)?)(?![\w.])")
_STRANGE = re.compile(r"\s?(?!(?:and/or|n/a|w/o)\b)[A-Za-zµΩ°%‰]+/[A-Za-zµΩ]", re.I)       # "5 mOsm/kg": none of it was read
_CUT_OFF = re.compile(r"\s?/\s?[A-Za-zµΩ]")                                                  # "5 mg/dose": only the mg was read
_RATE = re.compile(r"\s*(?:/|per\b)\s*")                                                     # 1 mg/5 mL
_HEDGE = re.compile(r"(?:less than|more than|greater than|smaller than|at least|at most|up to|below|above|under|over|between|from|not|[<>≤≥±])\s*$", re.I)


@dataclass(frozen=True)
class Found:
    values: tuple            # one number, or two if the comma or the dot is ambiguous
    unit: tuple | None       # (factor, dimensions)
    hedged: bool
    strange: bool = False    # a unit follows that we can't read, or only half of it
    rival: bool = False      # "1 m or 2 kg": the reply offers something of another kind instead
    dotted: bool = False     # 1.250, which is 1250 in many languages


@dataclass(frozen=True)
class Verdict:
    kind: str                # "right", "wrong" or "unclear"
    note: str

    @property
    def accepted(self) -> bool:
        return self.kind == "right"


def final_part(reply: str) -> str:
    """The last \\boxed{...}, else what follows the last "answer", else the last line with a number."""
    at = reply.rfind("\\boxed{")
    if at >= 0:
        depth, start = 0, at + 6
        for i in range(start, len(reply)):
            depth += (reply[i] == "{") - (reply[i] == "}")
            if depth == 0:
                return tidy(reply[start + 1:i])
    marks = list(_MARK.finditer(reply))
    if marks and re.search(r"\d", reply[marks[-1].end():]):
        return tidy(next(x for x in reply[marks[-1].end():].split("\n") if re.search(r"\d", x)))
    lines = [x for x in reply.split("\n") if re.search(r"\d", x)]
    return tidy(lines[-1]) if lines else ""


def quantities(text: str, decimal_comma: bool = False) -> list[Found]:
    """Every number with its unit. In a chain "a = b = c" only what follows the last equals sign counts,
    unless that sign stands in brackets, as in "16 kN (at x = 2 m)"."""
    outside = re.sub(r"\([^()]*\)", lambda m: "_" * len(m[0]), text)
    last = max(outside.rfind("="), outside.rfind("≈"))
    if last >= 0 and re.search(r"\d", outside[last:]):
        text = text[last + 1:]
    out, at = [], 0
    while m := _NUMBER.search(text, at):
        read, stop = _number(m, text, decimal_comma)
        dotted = stop == m.end(2) and bool(_DOTTED.fullmatch(m[2]))
        if (below := _BELOW.match(text, stop)) and float(below[1]):          # 56/3
            read, stop = [v / float(below[1]) for v in read], below.end()
        unit, end = read_unit(text[stop:])
        strange = bool((_CUT_OFF if unit else _STRANGE).match(text, stop + end))
        if unit and (rate := _RATE.match(text, stop + end)) and (n := _NUMBER.match(text, rate.end())):
            by, after = _number(n, text, decimal_comma)
            other, more = read_unit(text[after:])
            if other is None or len(by) > 1 or not by[0] or any(other[1][7:9]):
                strange = True                                 # 5 mg per 2 tablets
            elif other[1] != unit[1]:                          # but 16 kN / 18 kN are two answers
                read, unit, end = [v / by[0] for v in read], _times(unit, other, -1), after + more - stop
                strange = bool(_CUT_OFF.match(text, stop + end))
        out.append((Found(tuple(read), unit, bool(_HEDGE.search(text[max(0, m.start() - 40):m.start()])), strange, dotted=dotted), m.start(), stop + end))
        at = stop + end
    for i in range(len(out) - 2, -1, -1):                     # "42 or 85 N", "40 to 45 N": the unit belongs to both
        (f, start, end), (after, begin, _) = out[i], out[i + 1]
        if f.unit is None and after.unit and _JOIN.match(text[end:begin]):
            out[i] = (Found(f.values, after.unit, f.hedged, after.strange, after.rival, f.dotted), start, end)
        elif f.unit and after.unit and f.unit[1] != after.unit[1] and re.fullmatch(r"\s*or\s*", text[end:begin], re.I):
            out[i] = (replace(f, rival=True), start, end)
            out[i + 1] = (replace(after, rival=True), *out[i + 1][1:])
    return [f for f, _, _ in out]


def parse_quantity(text: str) -> tuple[float, str]:
    """A reference written as text, "87.97 N·m" or just "42", as number and unit for grade()."""
    t = tidy(text).strip()
    m = _NUMBER.match(t)
    read, stop = _number(m, t) if m else ([], 0)
    if len(read) != 1:
        raise ValueError(f"{text!r} isn't one clear number with a unit" + (", write 1234 or 1.234" if len(read) == 2 else ""))
    unit = t[stop:].strip()
    if unit:
        parse_unit(unit)                                       # fails now and not in the middle of a run
    return read[0], unit


def _as_moles(d: tuple) -> tuple:
    return (*d[:5], d[5] + d[9], *d[6:9], d[10])


def grade(reply: str, reference: float, unit: str, tol: float = 0.02, need_unit: bool = False,
          decimal_comma: bool = False) -> Verdict:
    """Is the final answer of the reply the reference, in any correct unit? decimal_comma is for replies in a
    language that writes 1.250,5 for 1250.5."""
    asked = parse_unit(unit) if unit else (1.0, (0.0,) * len(DIMS))
    want = reference * asked[0]
    close = lambda v, w: abs(v - w) <= tol * abs(w) * (1 + 1e-9)      # 1.02 for 1 is 2 % off, not more
    found = quantities(final_part(reply), decimal_comma)
    if not found:
        return Verdict("wrong", "no number in the final answer")
    same_kind = [f for f in found if f.unit and f.unit[1] == asked[1]]
    pool = same_kind or [f for f in found if f.unit is None] or found
    si = [tuple(v * (f.unit or asked)[0] for v in f.values) for f in pool]
    x = [b for b in si[0] if all(any(close(a, b) for a in other) for other in si[1:])]      # "1,250 N (1.25 kN)" is 1250 N
    if not x:
        return Verdict("unclear", "several different answers")
    if any(f.rival for f in pool):
        return Verdict("unclear", "several different answers")
    if any(f.hedged for f in pool):
        return Verdict("unclear", "a limit, not an answer")
    if any(f.strange for f in pool):
        return Verdict("unclear", "a unit I don't know")
    f = pool[0]
    if f.unit and f.unit[1] != asked[1] and _as_moles(f.unit[1]) == _as_moles(asked[1]):
        return Verdict("unclear", "equivalents and moles differ by the charge")
    if f.unit and f.unit[1] != asked[1]:
        return Verdict("wrong", "a unit of another kind")
    hits = [close(v, want) for v in x]
    if any(hits) and not hits[0]:
        return Verdict("unclear", "right only the English way" if decimal_comma else "right only with a decimal comma")
    if not any(hits) and any(close(v, want) for v in si[0]):
        return Verdict("unclear", "several different answers")     # "1,250 N or 1.25 N" for 1250 N
    if hits[0]:
        if f.unit is None:
            if unit and need_unit:
                return Verdict("unclear", "the number is right, the unit is missing")
            return Verdict("right", "no unit given" if unit else "")
        return Verdict("right", "" if math.isclose(f.unit[0], asked[0], rel_tol=1e-9) else "written in another unit")
    if close(-x[0], want):
        return Verdict("wrong", "wrong sign")
    if f.unit and close(f.values[0], reference):
        return Verdict("wrong", "right number, wrong unit")
    if f.dotted and not decimal_comma and close(1000 * x[0], want):
        return Verdict("unclear", "right only with a dot for thousands")
    return Verdict("wrong", "wrong number")
