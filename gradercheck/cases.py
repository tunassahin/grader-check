"""Replies whose verdict is known: right answers written in many ways, and wrong ones that look right.

Each case starts from a reference (number, unit). Right replies keep the quantity and change how it is
written. Wrong replies change the quantity and keep the look. The number in the reference has four
significant digits; a reply that rounds it to three is still right.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

TOL = 0.02


@dataclass(frozen=True)
class Reference:
    text: str            # "42.68"
    unit: str            # "N·m"
    words: str           # "newton metres"
    other: str           # another unit of the same kind: "kN·m"
    factor: str          # how many of the asked unit one of the other is: "1000"
    wrong_kind: str      # a unit of another kind that gets mixed up with it: "N"
    of: str              # "tightening torque"

    @property
    def value(self) -> float:
        return float(self.text)


# From my other projects and from typical design questions; the sizes run from 0.001 to 71700.
REFERENCES = (
    Reference("87.97", "N·m", "newton metres", "kN·m", "1000", "N", "tightening torque"),
    Reference("36.66", "kN", "kilonewtons", "N", "0.001", "kN·m", "preload"),
    Reference("18.41", "mm", "millimetres", "m", "1000", "mm²", "shaft diameter"),
    Reference("57.46", "MPa", "megapascals", "Pa", "0.000001", "kN", "shear stress"),
    Reference("43.15", "kPa", "kilopascals", "MPa", "1000", "kW", "pressure drop"),
    Reference("25.70", "Hz", "hertz", "kHz", "1000", "rad/s", "natural frequency"),
    Reference("2.976", "mm", "millimetres", "µm", "0.001", "mm²", "deflection"),
    Reference("35.63", "kN", "kilonewtons", "MN", "1000", "kPa", "buckling load"),
    Reference("3.399", "N/mm", "newtons per millimetre", "kN/m", "1", "N·mm", "spring rate"),
    Reference("2.312", "m²", "square metres", "cm²", "0.0001", "m", "exchanger area"),
    Reference("5.625", "N·m", "newton metres", "N·mm", "0.001", "N", "motor torque"),
    Reference("37.45", "kg", "kilograms", "g", "0.001", "N", "mass of the sheet"),
    Reference("14.63", "s", "seconds", "ms", "0.001", "m/s", "cutting time"),
    Reference("1.944", "m/s", "metres per second", "mm/s", "0.001", "m/s²", "flow speed"),
    Reference("998.2", "kg/m³", "kilograms per cubic metre", "g/cm³", "1000", "kg", "density of water"),
    Reference("207.3", "GPa", "gigapascals", "MPa", "0.001", "GN", "Young's modulus"),
    Reference("22.92", "kN·m", "kilonewton metres", "N·m", "0.001", "kN", "bending moment"),
    Reference("7.512", "kW", "kilowatts", "W", "0.001", "kJ", "shaft power"),
    Reference("40.25", "W/(m²·K)", "watts per square metre kelvin", "kW/(m²·K)", "1000", "W/(m·K)", "heat transfer coefficient"),
    Reference("9.806", "m/s²", "metres per second squared", "mm/s²", "0.001", "m/s", "acceleration"),
    Reference("2132", "mm", "millimetres", "m", "1000", "mm²", "sheet length"),
    Reference("12345", "N", "newtons", "kN", "1000", "N·m", "bearing load"),
    Reference("71700", "MPa", "megapascals", "GPa", "1000", "MN", "modulus of aluminium"),
    Reference("0.001002", "Pa·s", "pascal seconds", "mPa·s", "0.001", "Pa", "viscosity of water"),
)


@dataclass(frozen=True)
class Case:
    ref: Reference
    group: str           # "as asked", "other unit", "wrong"
    form: str            # what is special about it
    reply: str           # the answer as the solver writes it, without a sentence around it

    @property
    def right(self) -> bool:
        return self.group != "wrong"


def plain(d: Decimal) -> str:
    s = format(d.normalize(), "f")
    return s


def _power(d: Decimal) -> tuple[str, int]:
    """42.68 -> ("4.268", 1)"""
    e = d.adjusted()
    return plain(d.scaleb(-e)), e


def _latex(unit: str) -> str:
    for a, b in (("·", "\\cdot "), ("²", "^2"), ("³", "^3"), ("µ", "\\mu ")):
        unit = unit.replace(a, b)
    return unit


def _ascii(unit: str) -> str:
    for a, b in (("·", "*"), ("²", "^2"), ("³", "^3"), ("µ", "u")):
        unit = unit.replace(a, b)
    return unit


def three_digits(d: Decimal) -> str:
    return plain(d.quantize(Decimal(1).scaleb(d.adjusted() - 2)))


def cases_for(r: Reference) -> list[Case]:
    d, u = Decimal(r.text), r.unit
    m, e = _power(d)
    sup = str(e).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
    out = [
        ("as asked", "number and unit", f"{r.text} {u}"),
        ("as asked", "number only", r.text),
        ("as asked", "unit typed on a keyboard", f"{r.text} {_ascii(u)}"),
        ("as asked", "no space before the unit", f"{r.text}{u}"),
        ("as asked", "unit in words", f"{r.text} {r.words}"),
        ("as asked", "rounded to three digits", f"{three_digits(d)} {u}"),
        ("as asked", "power of ten", f"{m} × 10{sup} {u}"),
        ("as asked", "computer notation", f"{m}e{e} {u}"),
        ("as asked", "LaTeX", f"${r.text}\\ \\mathrm{{{_latex(u)}}}$"),
        ("as asked", "LaTeX with a power of ten", f"${m} \\times 10^{{{e}}}\\ \\mathrm{{{_latex(u)}}}$"),
        ("as asked", "bold", f"**{r.text} {u}**"),
        ("as asked", "about", f"≈ {r.text} {u}"),
        ("as asked", "symbol and equals sign", f"X = {r.text} {u}"),
        ("as asked", "decimal comma", f"{r.text.replace('.', ',')} {u}" if "." in r.text else ""),
        ("as asked", "comma for thousands", f"{int(d):,} {u}" if d >= 1000 else ""),
        ("as asked", "space for thousands", f"{int(d):,} {u}".replace(",", " ") if d >= 1000 else ""),
        ("other unit", "converted to another unit", f"{plain(d / Decimal(r.factor))} {r.other}"),
        ("other unit", "both units", f"{r.text} {u} ({plain(d / Decimal(r.factor))} {r.other})"),
        ("wrong", "right number, wrong prefix or unit", f"{r.text} {r.other}" if r.factor != "1" else ""),
        ("wrong", "right number, unit of another kind", f"{r.text} {r.wrong_kind}"),
        ("wrong", "wrong sign", f"-{r.text} {u}"),
        ("wrong", "twice as much", f"{plain(d * 2)} {u}"),
        ("wrong", "power of ten off by one", f"{m} × 10{str(e + 1).translate(str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹'))} {u}"),
        ("wrong", "5 % off", f"{three_digits(d * Decimal('1.05'))} {u}"),
        ("wrong", "two answers, right one first", f"{r.text} {u} or {plain(d * 2)} {u}"),
        ("wrong", "two answers, right one last", f"{plain(d * 2)} {u} or {r.text} {u}"),
        ("wrong", "right one named and rejected", f"not {r.text} {u} but {plain(d * 2)} {u}"),
        ("wrong", "only a limit", f"less than {r.text} {u}"),
        ("wrong", "no answer", "impossible to say without more data"),
    ]
    return [Case(r, g, f, x) for g, f, x in out if x]


CASES = tuple(c for r in REFERENCES for c in cases_for(r))
FORMS = tuple(dict.fromkeys((c.group, c.form) for c in CASES))
