import json
import re
from decimal import Decimal
from pathlib import Path

import pytest

from gradercheck import CASES, REFERENCES, TOL, check, grade
from gradercheck.__main__ import main
from gradercheck.graders import BUILT_IN, contains, last_number, with_units
from gradercheck.units import parse_unit

ROOT = Path(__file__).resolve().parent.parent


def test_the_references_are_consistent():
    for r in REFERENCES:
        assert len(r.text.replace(".", "").strip("0")) >= 3 and r.value > 0
        (fa, da), (fb, db), (_, dc) = parse_unit(r.unit), parse_unit(r.other), parse_unit(r.wrong_kind)
        assert da == db != dc, r
        assert fb / fa == pytest.approx(float(r.factor)), r
        assert parse_unit(r.words)[1] == da and parse_unit(r.words)[0] == pytest.approx(fa), r


def test_wrong_replies_are_wrong_by_more_than_the_tolerance():
    """Without the unit reader: compare the numbers in the text by hand."""
    for c in CASES:
        d = Decimal(c.ref.text)
        if c.form == "5 % off":
            x = Decimal(c.reply.split()[0])
            assert abs(x / d - 1) > Decimal("0.045") > TOL
        if c.form == "rounded to three digits":
            assert abs(Decimal(c.reply.split()[0]) / d - 1) < Decimal("0.005")


def test_every_reply_has_exactly_one_group():
    assert len({(c.ref, c.form) for c in CASES}) == len(CASES) == 650
    assert {c.group for c in CASES} == {"as asked", "other unit", "wrong"}


def test_the_unit_grader_never_accepts_a_wrong_reply():
    for wrap in ("The {of} is {answer}.", "The {of} is $\\boxed{{answer}}$.", "Some work: 3 × 4 = 12.\n\n{answer}", "ANSWER: {answer}"):
        r = check(with_units, wrap=wrap)
        assert r.share("wrong") == 0 and r.crashes == 0
        assert r.share("other unit") == 1
        left = {c.form for c, _ in r.mistakes}
        assert left <= {"decimal comma"}                       # 2,976 mm could also be 2976 mm


def test_the_simple_graders_fail_as_the_readme_says():
    a, b = check(contains), check(last_number)
    assert a.accepted["wrong", "right number, unit of another kind"] == b.accepted["wrong", "right number, unit of another kind"] == 24
    assert b.accepted["as asked", "computer notation"] == 0
    assert a.share("wrong") > 0.6 and 0.3 < b.share("wrong") < 0.4


def test_a_grader_that_crashes_is_counted_not_fatal():
    def bad(reply, number, unit):
        raise RuntimeError
    r = check(bad)
    assert r.crashes == len(CASES) and r.share("as asked") == 0


def test_saved_study_matches_the_built_in_graders():
    """studies/third_party.json has to be from this version of the cases."""
    saved = json.loads((ROOT / "studies" / "third_party.json").read_text())["graders"]
    for name, g in BUILT_IN.items():
        wrap = {"sentence": "The {of} is {answer}.", "boxed": "The {of} is $\\boxed{{answer}}$.",
                "last line": "The {of} follows from the given data.\n\n{answer}"}[saved[name]["layout"]]
        r = check(g, wrap=wrap)
        assert [[*k, r.accepted[k], n] for k, n in r.total.items()] == saved[name]["forms"]


def test_command_line(tmp_path, capsys):
    f = tmp_path / "mine.py"
    f.write_text("def grade(reply, number, unit):\n    return number in reply\n")
    assert main([str(f), "--mistakes", "2"]) == 0 and main([str(f), "--strict"]) == 1
    out = capsys.readouterr().out
    assert re.search(r"unit of another kind +24 of 24   <--", out) and "refused: '" in out
    f.write_text("x = 1\n")
    with pytest.raises(SystemExit):
        main([str(f)])
    with pytest.raises(SystemExit):
        main([str(f), "--wrap", "nothing here"])


def test_accepts_only_its_own_reference():
    """Every right reply against every other reference: nothing may pass by accident."""
    for c in CASES:
        if c.right and c.form != "number only":
            for r in REFERENCES:
                same = parse_unit(r.unit)[1] == parse_unit(c.ref.unit)[1]
                a, b = r.value * parse_unit(r.unit)[0], c.ref.value * parse_unit(c.ref.unit)[0]
                if not same or abs(a / b - 1) > 0.05:
                    assert not grade(c.reply, r.value, r.unit, TOL).accepted, (c.reply, r)
