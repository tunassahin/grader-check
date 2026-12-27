"""Do the calculations written in a worked solution give the numbers written after them?

    steps("A = 0.5 * 1260 * 0.0004 = 0.252 m²")          ->  one step, it adds up
    steps("r = 1.887^{2.857} \\approx 5.42")             ->  one step, off: 1.887^2.857 is 6.14

An answer key is often a worked solution, and it can contain a slip. This reads every "left = right" in
which both sides are plain numbers, works out both and compares. Rounding is taken into account: 1.89 can
be anything from 1.885 to 1.895, and so can every other number with a decimal point.

A step is "ok", "off", or "scale" if the two sides differ by a power of ten, 60, 3600 or 3.6. That is often
a change of units (0.4 * 2 = 800 mm) and sometimes a slip, so a person should look.

It can't see a wrong formula, a wrong unit or a sentence that makes no sense. Steps with letters in them
(F = m * a) are skipped.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from .units import _symbol, tidy

TOL = 0.01                       # on top of the rounding
LONGEST = 400                    # characters on one side of the equals sign


@dataclass(frozen=True)
class Step:
    left: str
    right: str
    value: float                 # what the left side gives
    stated: float                # what the right side says
    kind: str                    # ok, off or scale


# --- reading --------------------------------------------------------------------------

_RELATION = re.compile(r"(?<![<>=!:])=(?!=)|≈|≅|≃|\\simeq|\\cong|\\doteq")
_BREAK = re.compile(r"\n|\\n(?![a-z])|\\\\(?![a-z])|;|&|<<|>>|[<>≤≥≠→⇒]|\\(?:le|ge|leq|geq|neq|to|implies|Rightarrow|rightarrow|quad|qquad)\b|\\[\[\]]")
_LEX = re.compile(r"""
    (?P<num>(?:\d{1,3}(?:,\d{3})+(?![\d])|\d+)(?:\.\d+)?|\.\d+)(?P<exp>[eE][-+]?\d+(?!\w|\.\d))?
  | (?P<op>\*\*|[-+*/^×·÷])
  | (?P<lp>[(\[{]) | (?P<rp>[)\]}])
  | (?P<cmd>\\[A-Za-z]+)
  | (?P<word>[^\W\d_]+)
  | (?P<pct>%)
  | (?P<punct>[.,:!?])
  | (?P<space>\s+)
  | (?P<other>.)""", re.X)
_FUNCTIONS = {"sqrt": math.sqrt, "ln": math.log, "exp": math.exp}
_UNSAFE_WORDS = {"sin", "cos", "tan", "cot", "sec", "csc", "log", "lg", "arcsin", "arccos", "arctan", "asin", "acos", "atan", "sinh",
                 "cosh", "tanh", "min", "max", "mod", "abs", "det", "lim", "sum", "gcd", "lcm", "ceil", "floor", "round", *_FUNCTIONS}
_NOT_THINGS = {"of", "is", "are", "was", "and", "or", "so", "because", "since", "then", "thus", "if", "when", "where", "as", "to", "the", "in",
               "at", "for", "with", "gives", "makes", "equals", "minus", "plus", "times", "that", "this", "we", "it", "which", "more", "less"}
_SUPER = re.compile("[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+")
_PLAIN = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_UNIT = re.compile(r"\s*([A-Za-zµΩ°]+(?:\s?\^\s?[({]?-?\d[)}]?)?(?:\s?[·*/]\s?[A-Za-zµΩ°]+(?:\s?\^\s?[({]?-?\d[)}]?)?)*)(?![A-Za-z^])")


@dataclass(frozen=True)
class _Token:
    kind: str
    text: str
    start: int
    end: int
    value: float = 0.0
    error: float = 0.0


def _powers(s: str) -> str:
    """^{a/b} -> ^(a/b), also with braces inside."""
    out, at = [], 0
    for m in re.finditer(r"\^\s*\{", s):
        if m.start() < at:
            continue
        depth, k = 1, m.end()
        while k < len(s) and depth and k - m.end() < LONGEST:
            depth += {"{": 1, "}": -1}.get(s[k], 0)
            k += 1
        if depth:
            continue
        out += [s[at:m.start()], "^(", _powers(s[m.end():k - 1]), ")"]
        at = k
    return "".join(out) + s[at:]


def _clean(text: str) -> str:
    text = re.sub(r"\\{2,}(?=[A-Za-z])", r"\\", text)                            # escaped once too often on the way into JSON
    s = re.sub(r"\\[dt]?frac(?![a-z])", r"\\ratio", text.replace("**", "^").replace("\\$", "").replace("$", "")).replace("√", "\\sqrt")
    s = _powers(s)
    s = re.sub(r"\\(?:left|right|displaystyle|bigl?|bigr|Bigl?|Bigr|cancel|boxed)(?![a-z])", " ", s)
    s = re.sub(r"(?<=\d)\{,\}(?=\d{3})", ",", s)
    s = _SUPER.sub(lambda m: "^(" + m[0].translate(_PLAIN) + ")", s)
    s = re.sub(r"(?<=[\d)\]}])(?:[ \t]+[xX][ \t]+(?=[\d(.])|[xX](?=\d))", " * ", s)
    s = tidy(s).replace("\\div", "÷").replace("\\pi", " π ").replace("€", "").replace("£", "")
    return s


def _half(text: str) -> float:
    """Half a unit in the last digit: 5.42 -> 0.005, 1500 -> 50."""
    text = text.replace(",", "")
    if "." in text:
        return 0.5 * 10.0 ** -len(text.split(".")[1])
    zeros = len(text) - len(text.rstrip("0"))
    return 0.5 * 10.0 ** zeros if text.strip("0") else 0.5


def _tokens(s: str) -> list[_Token]:
    out, at = [], 0
    while at < len(s):
        m = _LEX.match(s, at)
        kind, text, end = m.lastgroup, m[0], m.end()
        if kind == "exp":
            kind = "num"
        if kind == "num" and m["exp"] and (len(m["exp"]) > 5 or abs(int(m["exp"][1:])) > 300):
            out.append(_Token("bad", text, at, end))                           # too large or too small to work with
        elif kind == "num":
            scale = 10.0 ** int(m["exp"][1:]) if m["exp"] else 1.0
            digits = m["num"]
            out.append(_Token("num", text, at, end, float(digits.replace(",", "")) * scale, (_half(digits) if "." in digits else 0.0) * scale))
        elif kind == "word" and text == "π":
            out.append(_Token("num", text, at, end, math.pi, 0.0))
        elif kind == "word":
            if text == "min" and out and out[-1].kind == "num":
                out.append(_Token("word", text, at, end))                      # 180 min
                at = end
                continue
            out.append(_Token("func" if text in _FUNCTIONS else "bad" if text.lower() in _UNSAFE_WORDS else "var" if len(text) == 1 else "word", text, at, end))
        elif kind == "cmd":
            name = text[1:]
            out.append(_Token("func" if name in _FUNCTIONS else "frac" if name == "ratio" else "bad", name, at, end))
        elif kind != "space":
            out.append(_Token(kind, text, at, end))
        at = end
    return out


# --- working out ----------------------------------------------------------------------


class _No(Exception):
    pass


class _Reader:
    """Reads as much of an expression as there is, from one token on. Every value carries its rounding error."""

    def __init__(self, s: str, tokens: list[_Token], at: int):
        self.s, self.t, self.at, self.operations, self.depth = s, tokens, at, 0, 0
        self.doubt = False           # could be meant in another way: 3/ 1/4, 2L + 8, 16/4π
        self.unit = ""

    def peek(self, k: int = 0) -> _Token | None:
        return self.t[self.at + k] if self.at + k < len(self.t) else None

    def sum(self) -> tuple[float, float]:
        self.unit = ""
        v, e = self.product()
        units = [self.unit]
        while (t := self.peek()) and t.kind == "op" and t.text in "+-":
            self.at += 1
            self.unit = ""
            w, f = self.product()
            units.append(self.unit)
            v, e = (v + w if t.text == "+" else v - w), e + f
            self.operations += 1
        if len(set(units)) > 1 and (units[-1] not in units[:-1] or any(units[:-1])) and any(units[:-1] or units):
            self.doubt = True        # 2L + 8, 4 pounds - 6 ounces, but not 5 + 3 apples
        self.unit = max(units, key=len)
        return v, e

    def product(self) -> tuple[float, float]:
        v, e = self.signed()
        divided = 0
        while t := self.peek():
            if t.kind == "op" and t.text in ("*", "/", "×", "·", "÷"):
                self.at += 1
                w, f = self.signed()
                divide = t.text in "/÷"
                self.doubt |= divide and divided > 0                            # 3/ 1/4
                divided += divide
            elif t.kind in ("lp", "func", "frac") and t.text != "{":           # 2(3), 5 sqrt(2)
                w, f = self.power()
                divide = False
                self.doubt |= divided > 0 or t.kind == "frac" or self.s[t.start - 1] == " "     # 1/2(3), 5 1/2, "12 (15 minutes)"
            elif t.text == "π":
                w, f = self.power()
                divide = False
                self.doubt |= divided > 0 or t.kind == "frac"                   # 1/2(3), 5 1/2
            else:
                break
            if divide:
                if w == 0:
                    raise _No
                v, e = v / w, e / abs(w) + abs(v) * (f / abs(w)) / abs(w)
            else:
                v, e = v * w, abs(v) * f + abs(w) * e
            if not math.isfinite(v) or not math.isfinite(e):
                raise _No
            self.operations += 1
        return v, e

    def signed(self) -> tuple[float, float]:
        t = self.peek()
        if t and t.kind == "op" and t.text in "+-":
            before = self.t[self.at - 1].text if self.at else ""
            if t.text == "+" and before in ("*", "/", "+", "-"):
                raise _No
            self.at += 1
            v, e = self.signed()
            return (-v if t.text == "-" else v), e
        return self.power()

    def power(self) -> tuple[float, float]:
        v, e = self.atom()
        t = self.peek()
        if t and t.text == "^":
            self.at += 1
            w, f = self.signed()
            f = 0.0 if f >= 0.0049 else f                                      # ^0.4 and ^1.67 are meant as written, ^0.286 is rounded
            self.operations += 1
            return self.numeric(lambda a, b: a ** b, (v, e), (w, f))
        return v, e

    def numeric(self, f, *args) -> tuple[float, float]:
        try:
            v = f(*(a for a, _ in args))
            if isinstance(v, complex) or not math.isfinite(v):
                raise _No
            error = 0.0
            for k, (a, d) in enumerate(args):
                if d:
                    moved = []
                    for x in (a - d, a + d):
                        try:
                            y = f(*(x if j == k else b for j, (b, _) in enumerate(args)))
                            if not isinstance(y, complex):
                                moved.append(abs(y - v))
                        except (ValueError, ZeroDivisionError):
                            pass
                    error += max(moved, default=0.0)
            return v, error
        except (ValueError, ZeroDivisionError, OverflowError) as e:
            raise _No from e

    def group(self, opening: str | None = None) -> tuple[float, float]:
        t = self.peek()
        if not t or t.kind != "lp" or opening and t.text != opening or self.depth > 40:
            raise _No
        self.at, self.depth = self.at + 1, self.depth + 1
        v = self.sum()
        end = self.peek()
        if not end or end.kind != "rp":
            raise _No
        self.at, self.depth = self.at + 1, self.depth - 1
        return v

    def atom(self) -> tuple[float, float]:
        t = self.peek()
        if t is None:
            raise _No
        if t.kind == "num":
            if re.match(r"0\d", t.text):
                raise _No                                                      # 0900
            self.at += 1
            v = t.value, t.error
            n = self.peek()
            if n and n.kind == "punct" and n.text == "," and n.start == t.end and (m := self.peek(1)) and m.kind == "num" and m.start == n.end:
                raise _No                                                      # 11,5
        elif t.kind == "frac":
            self.at += 1
            a, b = self.group("{"), self.group("{")
            if b[0] == 0:
                raise _No
            self.operations += 1
            v = a[0] / b[0], a[1] / abs(b[0]) + abs(a[0]) * (b[1] / abs(b[0])) / abs(b[0])
        elif t.kind == "func":
            self.at += 1
            v = self.numeric(_FUNCTIONS[t.text], self.group())
            self.operations += 1
        else:
            v = self.group()
        n = self.peek()
        if n and n.kind == "pct":
            self.at += 1
            v = v[0] / 100, v[1] / 100
        else:
            self.skip_unit()
        return v

    def skip_unit(self) -> None:
        """8500 kg * 9.81 m/s^2 and (3 apples + 2 apples): the words don't count."""
        n = self.peek()
        if not n or n.kind not in ("word", "var") and n.text != "°":
            return
        attached = n.start == self.t[self.at - 1].end
        m = _UNIT.match(self.s, n.start)
        if m and all(_symbol(u) for u in re.findall(r"[A-Za-zµΩ°]+", m[1])):
            while (t := self.peek()) and t.start < m.end():
                self.at += 1
            self.unit, self.doubt = m[1], self.doubt or attached and n.text != "°"    # 5kN, but also 6N - 5 = 67
            return
        k = 0
        while (t := self.peek(k)) and t.kind == "word" and t.text.lower() not in _NOT_THINGS and k < 4:
            k += 1
        t = self.peek(k)
        if k and (t is None or t.kind == "rp" or t.kind == "op"):
            self.unit = " ".join(t.text for t in self.t[self.at:self.at + k])
            self.at += k
            self.doubt |= attached or k > 2


def _show(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\\ratio", "\\frac")).strip()


def _left(s: str) -> tuple[float, float, str, bool] | None:
    """The longest calculation that ends where the equals sign begins."""
    tokens = _tokens(s)
    for k, t in enumerate(tokens):
        if t.kind not in ("num", "lp", "func", "frac") and not (k == 0 and t.text == "-"):
            continue
        if k:
            before = tokens[k - 1]
            if before.kind == "punct" and (before.end == t.start or k > 1 and tokens[k - 2].kind in ("num", "op")) or before.kind not in ("word", "punct"):
                continue                                                       # .84, "14, 400", ". 84"
            if before.kind == "word" and (before.end == t.start or before.text == "and" and k > 1 and tokens[k - 2].kind == "num"):   # H2, 1 and 1/4
                continue
        r = _Reader(s, tokens, k)
        try:
            v, e = r.sum()
        except (_No, OverflowError, RecursionError):
            continue
        if r.at == len(tokens) and r.operations:
            if _POWER_OF_TEN.fullmatch(s[t.start:].strip()):                   # 3 × 10^5 is a number, not a calculation
                return None
            return v, e, _show(s[t.start:]), r.doubt
    return None


def _right(s: str) -> tuple[float, float, str, bool, bool] | None:
    """The number or calculation right after the equals sign."""
    tokens = _tokens(s)
    if not tokens or tokens[0].kind not in ("num", "lp", "func", "frac") and tokens[0].text not in ("-", "+"):
        return None
    r = _Reader(s, tokens, 0)
    try:
        v, e = r.sum()
    except (_No, OverflowError, RecursionError):
        return None
    last, n = tokens[r.at - 1], r.peek()
    percent = last.kind == "pct"
    if n and (n.kind in ("num", "op", "lp", "bad", "frac", "func") or n.text in (":", "!", "/", "±")):
        return None
    if n and n.text == "and" and (m := r.peek(1)) and m.kind == "num":         # 17/3 = 5 and 2/3
        return None
    if n and n.kind in ("var", "word") and n.start == last.end:                # 1.2Y / 1.2
        r.doubt = True
    if n and n.kind in ("var", "word") and re.fullmatch(r"R|r|remainder|mod|million|billion|thousand|hundred|dozen", n.text):
        return None
    if not r.operations and (m := next((t for t in tokens[:2] if t.kind == "num"), None)):
        digits = re.match(r"[\d.,]*\d", m.text)
        if digits and "." not in m.text:
            scale = 10.0 ** int(x[1]) if (x := re.search(r"[eE]([-+]?\d+)$", m.text)) else 1.0
            e = min(_half(digits[0]) * scale, 0.01 * abs(v) + 0.5) * (0.01 if percent else 1)
    return v, e, _show(s[tokens[0].start:last.end]), percent, r.doubt


_ONLY_PERCENT = re.compile(r"[-+]?\s*[\d.,]+\s*%(?:\s*[-+]\s*[\d.,]+\s*%)+")                 # 50% + 50%
_POWER_OF_TEN = re.compile(r"[-+]?(?:[\d.,]+\s*[×*·]\s*)?10\^\(?[-+]?\d+\)?(?:\s*[A-Za-zµΩ°][^=]*)?")
SCALES = (60.0, 3600.0, 3.6, 1000 / 3600 * 60)


def _is_scale(ratio: float, slack: float) -> bool:
    if ratio <= 0:
        return False
    k = round(math.log10(ratio))
    if k and abs(ratio / 10.0 ** k - 1) <= slack:
        return True
    return any(abs(r / s - 1) <= slack for s in SCALES for r in (ratio, 1 / ratio))


def steps(text: str, tol: float = TOL) -> list[Step]:
    """Every calculation in the text whose two sides are plain numbers."""
    out = []
    for piece in _BREAK.split(_clean(text)):
        sides = _RELATION.split(piece)
        for a, b in zip(sides, sides[1:]):
            if len(a) > LONGEST:
                a = a[-LONGEST:].partition(" ")[2]
            if not (right := _right(b[:LONGEST])) or not (left := _left(a)):
                continue
            (v, e, shown, doubt), (w, f, said, percent, doubt_too) = left, right
            kind = "off"
            for stated, half in ((w, f), (100 * w, 100 * f)) if percent and not _ONLY_PERCENT.fullmatch(shown) else ((w, f),):
                if abs(v - stated) <= e + half + tol * max(abs(v), abs(stated)) + 1e-12:
                    kind = "ok"
                elif kind == "off" and v and stated and _is_scale(stated / v, tol + e / abs(v) + half / abs(stated)):
                    kind = "scale"
            if kind != "ok" and (doubt or doubt_too):
                continue
            out.append(Step(shown, said, v, w, kind))
    return out


def off(text: str, tol: float = TOL) -> list[Step]:
    """Only the ones that don't add up."""
    return [s for s in steps(text, tol) if s.kind == "off"]
