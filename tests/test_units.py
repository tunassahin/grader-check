import math
import random
import time

import pytest

from gradercheck import REFERENCES, grade
from gradercheck.units import PREFIX, UNITS, final_part, parse_quantity, parse_unit, quantities, read_unit, tidy

L, M, T, A, K, N_, R = range(7)


def dims(text):
    return parse_unit(text)[1]


@pytest.mark.parametrize("a, b, factor", [
    ("kN·m", "N·m", 1e3), ("N/mm", "kN/m", 1), ("MPa", "N/mm²", 1), ("bar", "Pa", 1e5), ("g/cm³", "kg/m³", 1e3),
    ("kW", "J/s", 1e3), ("rpm", "rad/s", 2 * math.pi / 60), ("deg", "rad", math.pi / 180), ("L/min", "m³/s", 1e-3 / 60),
    ("mPa·s", "Pa·s", 1e-3), ("cm²", "m²", 1e-4), ("mm^4", "m^4", 1e-12), ("km/h", "m/s", 1 / 3.6), ("kWh", "J", 3.6e6),
    ("psi", "kPa", 6.894757293168), ("t", "kg", 1e3), ("kNm", "N·m", 1e3), ("Nmm", "N·m", 1e-3), ("W/m2K", "W/(m²·K)", 1),
    ("W m^-2 K^-1", "W/m²/K", 1), ("kg·m²/s²", "J", 1), ("kilonewton metres", "N·m", 1e3), ("metres per second squared", "m/s²", 1),
    ("cubic millimetres", "mm³", 1), ("square metres", "m²", 1), ("newton-metres", "N·m", 1), ("percent", "%", 1),
    ("W/(m²·°C)", "W/(m²·K)", 1), ("lb", "kg", 0.45359237), ("hp", "W", 745.6998715822702), ("kΩ", "V/A", 1e3), ("kcal", "J", 4184),
    ("mcg", "mg", 1e-3), ("mL/hr", "L/h", 1e-3), ("cc", "mL", 1), ("mmHg", "Pa", 133.322387415), ("mcg/kg/min", "mg/kg/hr", 0.06),
    ("mEq/L", "Eq/m³", 1), ("meq/L", "mEq/L", 1), ("micromol/L", "mmol/m³", 1), ("millimoles", "mol", 1e-3), ("mIU/L", "µIU/mL", 1), ("secs", "s", 1), ("mg/kg/day", "g/kg/day", 1e-3), ("IU", "mIU", 1e3)])
def test_unit_factors(a, b, factor):
    (fa, da), (fb, db) = parse_unit(a), parse_unit(b)
    assert da == pytest.approx(db)
    assert fa / fb == pytest.approx(factor, rel=1e-12)


@pytest.mark.parametrize("a, b", [("N", "N·m"), ("Hz", "rad/s"), ("MPa", "kN"), ("m/s", "m/s²"), ("W/(m·K)", "W/(m²·K)"), ("kg", "N"), ("°C", "K"), ("°C", "°F"), ("mEq/L", "mmol/L"), ("IU", "mg"), ("mg/kg", "mg")])
def test_units_of_different_kinds(a, b):
    assert dims(a) != dims(b)


def test_every_prefix_with_every_unit():
    for p, f in PREFIX.items():
        for u, (g, d) in UNITS.items():
            got, end = read_unit(p + u)
            if p + u in ("mol", "min", "cd", "pt"):
                continue
            assert end == len(p + u) and got[1] == d and got[0] == pytest.approx(f * g), p + u


@pytest.mark.parametrize("bad", ["furlong", "N·", "kg banana", ""])
def test_unknown_units_are_refused(bad):
    if bad == "N·":
        assert read_unit("N·")[1] == 1                  # a dangling dot is ignored
    else:
        with pytest.raises(ValueError):
            parse_unit(bad)


@pytest.mark.parametrize("text, want", [
    ("12,345 N", 12345), ("12 345 N", 12345), ("12,345.6 N", 12345.6), ("1.234,5 N", 1234.5), ("0,123 N", 0.123), ("42,68 N", 42.68),
    ("4.268e1 N", 42.68), ("4.268 × 10¹ N", 42.68), ("4.268 x 10^1 N", 42.68), ("4.268·10^1 N", 42.68), ("$4.268\\times10^{1}$ N", 42.68),
    ("-3 N", -3), ("−3 N", -3), (".5 N", 0.5), ("$\\frac{28}{3}\\ \\mathrm{N}$", 28 / 3), ("118/3 N", 118 / 3), ("1.002 × 10⁻³ N", 0.001002)])
def test_numbers(text, want):
    q = quantities(tidy(text))
    assert len(q) == 1 and q[0].values[0] == pytest.approx(want, rel=1e-12)
    assert q[0].unit[1] == dims("N")


def test_random_quantities_survive_a_round_trip():
    """Any number, any unit, any of six notations: the reader gets the same SI value back."""
    rng = random.Random(4)
    units = ["N·m", "kN", "MPa", "m/s²", "kg/m³", "W/(m²·K)", "mm", "rpm", "Hz", "µm", "kJ", "N/mm"]
    for _ in range(3000):
        x, u = rng.uniform(1, 10) * 10 ** rng.randint(-4, 5), rng.choice(units)
        e = math.floor(math.log10(x))
        s = rng.choice([f"{x:.6g}", f"{x:.5e}", f"{x / 10**e:.5f} × 10^{e}", f"{x / 10**e:.5f} \\times 10^{{{e}}}", f"{x:.3f}" if x > 1 else f"{x:.8f}",
                        f"{x:,.4f}" if x > 10 else f"{x:.7g}"])
        q = quantities(tidy(f"{s} {u}"))
        assert len(q) == 1, (s, u, q)
        assert q[0].values[0] * q[0].unit[0] == pytest.approx(x * parse_unit(u)[0], rel=3e-3), (s, u)


def test_the_final_part_of_a_reply():
    text = "First T = 12 N·m.\nThen the answer is 42.7 N·m.\nHope that helps."
    assert final_part(text) == "42.7 N·m."
    assert final_part("so \\boxed{12} and then \\boxed{42.7\\ \\text{N·m}}") == "42.7 N·m"
    assert final_part("a = 12 N\n\n**b = 7 mm**\nDone.") == "b = 7 mm"
    assert final_part("no idea") == ""


@pytest.mark.parametrize("reply, kind, note", [
    ("42.7 N·m", "right", ""),
    ("0.0427 kN·m", "right", "written in another unit"),
    ("42.7", "right", "no unit given"),
    ("T = 0.2·213.4 = 42.68 N·m", "right", ""),
    ("42.68 N·m (0.04268 kN·m)", "right", ""),
    ("The torque is 42.68 N·m at 960 rpm", "right", ""),
    ("It is 42.68 N·m (at x = 2 m)", "right", ""),
    ("42.7 kN·m", "wrong", "right number, wrong unit"),
    ("42.7 N", "wrong", "a unit of another kind"),
    ("-42.7 N·m", "wrong", "wrong sign"),
    ("44.8 N·m", "wrong", "wrong number"),
    ("no idea", "wrong", "no number in the final answer"),
    ("42.68 °C", "wrong", "a unit of another kind"),
    ("42.7 or 85.4 N·m", "unclear", "several different answers"),
    ("40 to 45 N·m", "unclear", "several different answers"),
    ("less than 42.7 N·m", "unclear", "a limit, not an answer"),
    ("42.68 N·m, below the limit of 60 N·m", "unclear", "several different answers"),
])
def test_verdicts(reply, kind, note):
    v = grade(reply, 42.68, "N·m")
    assert (v.kind, v.note) == (kind, note)


def test_a_comma_that_only_fits_as_a_decimal_comma_is_unclear():
    assert grade("1,234 N", 1.234, "N").kind == "unclear"
    assert grade("1,234 N", 1234, "N").kind == "right"
    assert grade("1,23 N", 1.234, "N").kind == "right"


def test_a_missing_unit_can_be_refused():
    assert grade("42.7", 42.68, "N·m", need_unit=True).kind == "unclear"
    assert grade("0.05", 0.05, "").kind == "right"


def test_tolerance_is_the_one_that_was_asked_for():
    for tol in (0.001, 0.01, 0.05):
        assert grade(f"{100 * (1 + 0.99 * tol):.6f} N", 100, "N", tol).accepted
        assert not grade(f"{100 * (1 + 1.01 * tol):.6f} N", 100, "N", tol).accepted
        assert not grade(f"{100 * (1 - 1.01 * tol):.6f} N", 100, "N", tol).accepted


@pytest.mark.parametrize("piece", ["×10", "10^", "5 ", "12.5 kN", "\\frac{1}{2}", "((((", "answer is "])
def test_a_long_reply_is_graded_in_time(piece):
    started = time.perf_counter()
    grade(piece * 10_000, 12.5, "kN")
    assert time.perf_counter() - started < 5                   # up to about 20 s before, and four times that for twice the length


@pytest.mark.parametrize("reply", ["12.5e99999 kN", "10^" + "9" * 5000, "12.5 mm^99999", "0 × 10^99999 kN"])
def test_an_absurd_exponent_is_not_right_and_does_not_crash(reply):
    assert not grade(reply, 12.5, "kN").accepted


@pytest.mark.parametrize("reply, number, unit, kind", [
    ("5000 mcg", 5, "mg", "right"), ("5 mcg", 5, "mg", "wrong"), ("5 g", 5, "mg", "wrong"), ("5 mg", 5, "mg/kg", "wrong"),
    ("125 mL/hr", 125, "mL/h", "right"), ("16 kPa", 120, "mmHg", "right"), ("1000 IU", 1000, "IU", "right"), ("5 IU", 5, "mg", "wrong"),
    ("5 mEq/L", 5, "mmol/L", "unclear"), ("5 mmol/L", 5, "mEq/L", "unclear"),            # the same for K+, not for Ca2+
    ("5 mOsm/kg", 5, "mmol/kg", "unclear"), ("5 mg/dose", 5, "mg", "unclear"), ("5 furlongs/h", 5, "km/h", "unclear"),
    ("5 mg per dose", 5, "mg", "right"), ("5 and/or 5", 5, "mg", "right"), ("40 or 50 mOsm/kg", 40, "mmol/kg", "unclear")])
def test_units_of_medicine_and_units_nobody_knows(reply, number, unit, kind):
    assert grade(f"The answer is {reply}.", number, unit).kind == kind


@pytest.mark.parametrize("reply, number, unit, verdict", [
    ("0,0001 mg", 0.0, "mg", "wrong"), ("0,0001 mg", 0.0001, "mg", "right"), ("1,2345 m", 1.2345, "m", "right"),
    ("1 234,5 mg", 1234.5, "kg", "wrong"), ("1 234,5 mg", 1234.5, "mg", "right"),
    ("10³ m", 3, "m", "wrong"), ("10³ m", 1000, "m", "right"), ("1 × 10 ^ 3 m", 1000, "m", "right"), ("$10^{-3}$ m", 1, "mm", "right"),
    ("-10^3 N", 1000, "N", "wrong"), ("10^999 N", 1000, "N", "wrong"),
    ("1 mg/5 mL", 1, "mg", "wrong"), ("1 mg/5 mL", 5, "mL", "wrong"), ("1 mg/5 mL", 0.2, "mg/mL", "right"), ("10 mg per 5 mL", 2, "mg/mL", "right"),
    ("80 km/1 h", 80, "km/h", "right"), ("5 mg per 2 tablets", 5, "mg", "unclear"), ("100 N/2", 100, "N", "unclear"), ("16 kN / 18 kN", 16, "kN", "unclear"),
    ("1 (m/s)·s", 1, "m/s²", "wrong"), ("1 (m/s)·s", 1, "m", "right"), ("4 (m/s)^2", 4, "m²/s²", "right"), ("4 (m/s)^2", 4, "m/s", "wrong"),
    ("12 (m/s)/s", 12, "m/s²", "right"), ("5 J/(kg·K)", 5, "J/kg·K", "right"),
    ("5‰", 5, "%", "wrong"), ("5‰", 0.5, "%", "right"),
    ("0.98 m", 1, "m", "right"), ("1.02 m", 1, "m", "right"), ("1.0201 m", 1, "m", "wrong"),
    ("1 m or 2 kg", 1, "m", "unclear"), ("3 m in 2 s", 3, "m", "right"),
])
def test_found_by_an_independent_check(reply, number, unit, verdict):
    assert grade(reply, number, unit).kind == verdict


def test_a_power_in_the_reference():
    assert parse_quantity("10^3 m") == (1000.0, "m")


@pytest.mark.parametrize("reply, number, kind, note", [
    ("1.250 N", 1250, "unclear", "right only with a dot for thousands"), ("1.250 N", 1.25, "right", ""), ("1.250 N", 2.5, "wrong", "wrong number"),
    ("1.250.000 N", 1250000, "right", ""), ("1.250.000 N", 1.25, "wrong", "wrong number"), ("0.250 N", 250, "wrong", "wrong number"),
    ("$87{,}97$ N", 87.97, "right", ""), ("$1{,}250$ N", 1250, "right", ""), ("$1{,}250$ N", 1.25, "unclear", "right only with a decimal comma"),
    ("1,250 N or 1.25 N", 1250, "unclear", "several different answers"), ("1,250 N or 1.25 N", 1.25, "right", ""), ("1,250 N (1.25 kN)", 1250, "right", ""),
    ("1250 N or 1.250 N", 1250, "unclear", "several different answers"),
])
def test_dots_and_commas_in_an_english_reply(reply, number, kind, note):
    v = grade(reply, number, "N")
    assert (v.kind, v.note) == (kind, note)


@pytest.mark.parametrize("reply, number, kind", [
    ("1.250 N", 1250, "right"), ("1.250 N", 1.25, "unclear"), ("1.250,5 N", 1250.5, "right"), ("1.250.000 N", 1250000, "right"),
    ("1,250 N", 1.25, "right"), ("1,250 N", 1250, "unclear"), ("0,250 N", 0.25, "right"), ("0.250 N", 0.25, "right"), ("0.250 N", 250, "wrong"),
    ("87,97 N", 87.97, "right"), ("87.97 N", 87.97, "right"), ("1,250.5 N", 1250.5, "right"), ("1 250,5 N", 1250.5, "right"),
    ("1,250 kN", 1250, "right"), ("1.250 kN", 1250, "unclear"), ("-1.250 N", 1250, "wrong"), ("1.250 N", 1300, "wrong"),
    ("1,250 × 10³ N", 1250, "right"), ("1.250 × 10³ N", 1250, "right"), ("1.250 × 10³ N", 1250000, "wrong"), ("1.250e3 N", 1250, "right"),
    ("1.250 N veya 1,25 kN", 1250, "right"), ("1.250 or 2.500 N", 1250, "unclear"), ("en az 1.250 mm", 1250, "wrong"),
])
def test_a_reply_in_a_language_with_a_decimal_comma(reply, number, kind):
    assert grade(reply, number, "N", decimal_comma=True).kind == kind


def _comma(v, places):
    return f"{v:,.{places}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def test_every_reference_and_3000_random_numbers_with_a_decimal_comma():
    for r in REFERENCES:
        places = len(r.text.partition(".")[2])
        assert grade(f"Cevap: {_comma(float(r.text), places)} {r.unit}", float(r.text), r.unit, decimal_comma=True).kind == "right", r.text
    rng = random.Random(7)
    for _ in range(3000):
        places, v = rng.randrange(4), 10 ** rng.uniform(0, 7)
        v = round(v, places)
        text = _comma(v, places)
        assert grade(f"Sonuç {text} N.", v, "N", tol=1e-9, decimal_comma=True).kind == "right", text
        for wrong in (v * 1000, v / 1000, v * 1.05):
            assert not grade(f"Sonuç {text} N.", wrong, "N", decimal_comma=True).accepted, (text, wrong)
