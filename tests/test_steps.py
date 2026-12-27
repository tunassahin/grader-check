import json
import random
import time

import pytest

from gradercheck.__main__ import main
from gradercheck.steps import off, steps


def kinds(text):
    return [s.kind for s in steps(text)]


@pytest.mark.parametrize("text", [
    "A = 0.5 * 1260 * 0.0004 = 0.252 m²",
    r"$\sigma = \frac{F}{A} = \frac{12000}{78.54} = 152.8\,\text{MPa}$",
    r"r = (1.887)^{\frac{1}{0.35}} \approx 6.14",
    r"d = \sqrt{\frac{4 \times 452}{\pi}} = 23.99 \mathrm{mm}",
    "She pays 3 x $4.50 = $13.50",
    "1,250 + 2,750 = 4,000",
    "3 apples + 2 apples = 5 apples",
    "8500 kg * 9.81 m/s^2 = 83385 N",
    "10⁻³ × 4 / 2 = 0.002",
    "20% of the total: 0.2 * 100 = 20%",
    "45/60 = 75%",
    "2(3 + 4) = 14",
    "-3 + 5 = 2",
    "e = exp(-0.5) = 0.6065",
])
def test_a_step_that_adds_up(text):
    assert kinds(text) == ["ok"] * len(kinds(text)) and kinds(text)


@pytest.mark.parametrize("text,value", [
    ("tau = 0.5 * 1260 * 0.0004 = 0.352", 0.252),
    (r"r = (1.887)^{2.857} \approx 5.42", 6.136),
    (r"T = 75 \times (0.125)^{0.4} = 75 \times 0.495 = 37.1", 32.65),
    (r"\frac{324}{368} = 1.02", 0.8804),
    ("r = (1.887)^{2.857} \\\\approx 5.42 \\\\mathrm{m}", 6.136),     # doubled backslashes
    ("so 4 + 4 + 6 = 18 hot dogs", 14),
])
def test_a_step_that_is_off(text, value):
    found = off(text)
    assert len(found) == 1 and found[0].value == pytest.approx(value, rel=1e-3)


@pytest.mark.parametrize("text", ["0.4 * 2 = 800 mm", "2 * 1.5 = 180 min", "72 / 2 = 10 m/s", "3 * 250 = 0.75 kN"])
def test_a_change_of_units_is_not_called_a_mistake(text):
    assert kinds(text) == ["scale"]


@pytest.mark.parametrize("text", [
    "F = m * a = 12",                 # letters
    "2L + 8 = 22",                    # an equation
    "6N - 5 = 67",
    "3x = 12",
    "28 / 1/5 = 140",                 # 28 / (1/5) was meant
    "17/3 = 5 and 2/3",
    "1 and 1/4 = 1.25",
    "x = 3 = 4",                      # no calculation
    "10^6 = 3.2",                     # a number, not a calculation
    "3 * 10^5 = 7",
    "sin 30 * 4 = 2",
    "11,5 * 2 = 23",                  # decimal comma
    "14, 400 / 80 = 180",
    "5:1 = 7",
    "7 + 3 <= 12",
    "0900 - 0130 = 0730",
    "4 pounds - 6 ounces = 58 ounces",
])
def test_what_it_leaves_alone(text):
    assert "off" not in kinds(text)


def test_rounding_of_the_inputs_counts():
    assert kinds("1.4^20 = 850") == ["ok"]                     # 837, but 1.41^20 is 965
    assert kinds("0.000142857^0.4 = 0.0546") == ["off"]        # 0.0290: the 0.4 is not a rounded number
    assert kinds("14^2 = 206") == ["off"]
    assert kinds("0.33 * 300 = 100") == ["ok"]                 # 0.33 can be 0.3333
    assert kinds("33 * 3 = 105") == ["off"]                    # 33 can't


def test_right_and_wrong_calculations_at_random():
    r = random.Random(7)
    for _ in range(3000):
        a, b, c = (round(r.uniform(1, 90), r.randint(0, 3)) for _ in range(3))
        text, v = r.choice([(f"{a} * {b} / {c}", a * b / c), (f"({a} + {b}) * {c}", (a + b) * c), (rf"\frac{{{a}}}{{{b}}} + {c}", a / b + c),
                            (rf"\sqrt{{{a}}} \times {b}", a ** .5 * b)])
        assert kinds(f"so {text} = {v:.4g} N") == ["ok"], text
        assert "ok" not in kinds(f"so {text} = {v * r.choice([0.6, 1.5]):.4g} N"), text


@pytest.mark.parametrize("piece", ["1 + ", "(", "2^", "3 = ", r"\frac{", "apples ", "9" * 50 + "^", "1 = 1 + "])
def test_long_text_is_read_in_time_and_without_a_crash(piece):
    started = time.perf_counter()
    steps(piece * 5000)
    assert time.perf_counter() - started < 5


def test_absurd_powers():
    assert steps("9^9^9^9 = 1") == []
    assert steps("10^99999 * 2 = 1") == []
    assert steps("1/0 = 3") == []


def test_command_line(tmp_path, capsys):
    rows = [{"answer": "3 * 4 = 12"}, {"answer": "2 * 8 = 24 hours"}, {"answer": "0.4 * 2 = 800 mm"}, {"answer": None}]
    f = tmp_path / "key.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    assert main(["steps", str(f), "--field", "answer"]) == 0
    out = capsys.readouterr().out
    assert "row 1: 2 * 8 = 24 hours   gives 16" in out and "row 2" not in out and "3 steps read in 4 solutions" in out
    assert main(["steps", str(f), "--field", "answer", "--strict", "--scale"]) == 1
    assert "row 2" in capsys.readouterr().out
    g = tmp_path / "key.csv"
    g.write_text('id,answer\n1,"5 + 3 = 9"\n', encoding="utf-8")
    assert main(["steps", str(g), "--field", "answer", "--strict"]) == 1
    t = tmp_path / "solution.md"
    t.write_text("5 + 3 = 8", encoding="utf-8")
    assert main(["steps", str(t), "--strict"]) == 0
    for wrong in (["steps", str(f)], ["steps", str(f), "--field", "nope"], ["steps", str(tmp_path / "none.csv"), "--field", "answer"]):
        with pytest.raises(SystemExit):
            main(wrong)


@pytest.mark.parametrize("text, kind", [
    ("50% + 50% = 1%", "scale"), ("50% + 50% = 100%", "ok"), ("1/2 = 50%", "ok"), ("1/2 * 100 = 50%", "ok"),
    ("1/4 = 0.001", "off"), ("1/4 = 1e-3", "off"), ("1/4 = 2.5e-1", "ok"), ("3*4 = 1e1", "off"),
    ("1/1e-200 = 1e200", "ok"), ("1e200/1e-200 = 5", None), ("1e300*2 = 2", "scale"), ("1e999*2 = 2", None), ("1+1 = 2e3.", "scale"), ("1500*2 = 3e3.", "ok"),
])
def test_found_by_an_independent_check(text, kind):
    assert [s.kind for s in steps(text)] == ([kind] if kind else [])
