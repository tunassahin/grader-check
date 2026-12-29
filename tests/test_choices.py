import json

import pytest

from gradercheck.__main__ import main
from gradercheck.choices import Question, contradictions, read_key


def kinds(*questions):
    return [f.kind for f in contradictions([Question(*q) for q in questions])]


def test_an_option_that_is_there_twice():
    a, b = contradictions([Question("q", ("88 N", "88  N.", "90 N"), 1), Question("r", ("1", "2", "2"), 0)])
    assert (a.kind, a.marked, b.kind, b.marked) == ("twice", True, "twice", False)


def test_capitals_and_empty_options_are_not_the_same():
    assert kinds(("voltage", ("5 mV", "5 MV"), 0)) == []
    assert kinds(("q", ("yes", "no", "", ""), 0)) == []


def test_labels_are_not_part_of_the_option():
    assert kinds(("q", ("(A)5", "(B) 6", "(C)5"), 1)) == ["twice"] and kinds(("q", ("A. 5", "B. 6", "C. 5"), 1)) == ["twice"]
    assert kinds(("q", ("(A) 5", "(A) 5 or 6", "7"), 1)) == []


def test_the_same_question_with_two_answers():
    o = ("20 mg", "60 mg", "80 mg")
    assert kinds(("The dose is", o, 0), ("the  dose is:", o, 1)) == ["conflict"]
    assert kinds(("The dose is", o, 0), ("the dose is:", ("80 mg", "20 mg"), 1)) == []          # same answer at another place
    assert kinds(("The dose is", o, 0), ("The dose is", ("5 mg", "60 mg"), 1)) == []            # 20 mg isn't on offer there
    assert kinds(("", o, 0), ("", o, 1)) == []                                                   # no text to compare


def test_ranges_turned_into_dates():
    assert kinds(("fibres", ("3-Jan", "10-May", "15-75"), 0)) == ["date"]
    assert kinds(("size in mm", ("0-0.5", "1.5-2.5", "2-Jan"), 0)) == ["date"]
    assert kinds(("World AIDS Day", ("1-Dec", "New Year", "Easter"), 0)) == []


@pytest.mark.parametrize("key, options", [(None, ("a", "b")), (2, ("a", "b")), (-1, ("a", "b")), (1, ("a", ""))])
def test_a_key_that_points_nowhere(key, options):
    assert kinds(("q", options, key)) == ["key"]


@pytest.mark.parametrize("value, first, want", [("C", 0, 2), ("(b)", 0, 1), ("d.", 0, 3), (1, 0, 1), ("1", 1, 0), (2.0, 0, 2), ("green", 0, 1),
                                                ("", 0, None), (None, 0, None), ("blue-green", 0, None), (["C"], 0, 2), (["A", "C"], 0, None)])
def test_reading_the_key(value, first, want):
    assert read_key(value, ("red", "green", "blue", "7"), first) == want


def test_command_line(tmp_path, capsys):
    rows = [{"p": "Text.", "q": "Which?", "o": ["x", "y", "x"], "k": "A"}, {"p": "Text.", "q": "Which?", "o": ["x", "y"], "k": "B"},
            {"p": "Another text.", "q": "Which?", "o": ["x", "y"], "k": "B"}]
    f = tmp_path / "t.jsonl"
    f.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    args = ["choices", str(f), "--question", "p,q", "--options", "o", "--key", "k"]
    assert main(args) == 0 and main([*args, "--strict"]) == 1
    out = capsys.readouterr().out
    assert "row 0 and 1: same question, other answer: 'x' or 'y'" in out and "row 0: the same option twice: 2 × 'x', marked right" in out
    c = tmp_path / "t.csv"
    c.write_text("q,a,b,k\nWhich?,1,2,1\nWhat?,3,4,2\n", encoding="utf-8")
    assert main(["choices", str(c), "--question", "q", "--options", "a,b", "--key", "k", "--first", "1", "--strict"]) == 0
    with pytest.raises(SystemExit):
        main(["choices", str(c), "--question", "nope", "--options", "a,b", "--key", "k"])


def test_a_long_list_is_cut(tmp_path, capsys):
    f = tmp_path / "t.json"
    f.write_text(json.dumps([{"q": str(i), "o": ["x", "y"], "k": "?"} for i in range(50)]), encoding="utf-8")
    main(["choices", str(f), "--question", "q", "--options", "o", "--key", "k", "--show", "3"])
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 5 and "47 more" in out[3] and "50 keys that can't be used" in out[4]


def test_millivolt_and_megavolt():
    def n(*questions):
        return sum(f.kind == "conflict" for f in contradictions([Question(*q) for q in questions]))
    assert n(("Which is a millivolt?", ("mV", "MV"), 0), ("Which is a millivolt?", ("mV", "MV"), 1)) == 1
    assert n(("1 mV in V", ("0.001", "1000000"), 0), ("1 MV in V", ("0.001", "1000000"), 1)) == 0
    assert n(("The answer in Min?", ("Yes", "No"), 0), ("the Answer in min", ("yes", "no"), 1)) == 1
    assert n(("Is it?", ("Yes", "No"), 0), ("is it", ("yes", "no"), 0)) == 0


def conflicts(*questions):
    return [f.rows for f in contradictions([Question(*q) for q in questions]) if f.kind == "conflict"]


@pytest.mark.parametrize("a, b, same", [("İZMİR?", "İzmir?", True), ("İZMİR?", "izmir", True), ("IŞIK", "ışık", True), ("Maße?", "Masse?", False), ("Straße", "STRAẞE", True), ("Σας", "ΣΑΣ", True)])
def test_letters_of_other_languages(a, b, same):
    assert conflicts((a, ("x", "y"), 0), (b, ("x", "y"), 1)) == ([(0, 1)] if same else [])


def test_many_copies_are_one_conflict():
    rows = [("Q", ("x", "y"), i % 2) for i in range(20000)]
    assert conflicts(*rows) == [(0, 1)]


def test_the_text_of_an_option_that_looks_like_a_place():
    assert read_key("20", ("10", "20")) == 1 and read_key("2", ("1", "2", "3")) == 2 and read_key("X", ("X", "Y")) == 0
    assert read_key("X", ("a", "b")) == 23 and read_key("B", ("B", "A")) == 1


@pytest.mark.parametrize("options, key", [("B,A,C", "A"), ("A,C", "C"), ("A,C", "B")])
def test_a_letter_is_the_name_of_a_column(tmp_path, capsys, options, key):
    f = tmp_path / "t.csv"
    f.write_text(f"q,B,A,C,k\nQ,blue,red,red,{key}\n", encoding="utf-8")
    code = main(["choices", str(f), "--question", "q", "--options", options, "--key", "k", "--strict"])
    out = capsys.readouterr().out
    assert ("marked right" in out) == (options == "B,A,C" or key == "C") and ("doesn't exist" in out) == (key == "B") and code == 1


def test_labels_and_texts_in_one_column(tmp_path, capsys):
    f = tmp_path / "t.json"
    f.write_text(json.dumps([{"q": "Q", "o": {"label": ["A", "C"], "text": ["red", "blue"]}, "k": k} for k in ("A", "C")]), encoding="utf-8")
    assert main(["choices", str(f), "--question", "q", "--options", "o", "--key", "k", "--strict"]) == 1
    out = capsys.readouterr().out
    assert "'red' or 'blue'" in out and "0 keys that can't be used" in out


@pytest.mark.parametrize("row, expected", [
    ({"o": {"label": ["A", "C"], "text": ["red", "blue"]}, "k": ["B"]}, "doesn't exist"),
    ({"o": {"label": ["A", "C"], "text": ["red", "red"]}, "k": ["C"]}, "marked right"),
    ({"o": {"label": ["1", "3"], "text": ["red", "blue"]}, "k": "2"}, "doesn't exist"),
    ({"o": {"label": ["A", "A"], "text": ["red", "blue"]}, "k": "A"}, "can't be read"),
    ({"o": 4, "k": "A"}, "doesn't exist"),
    ({"o": "['red', 'red']", "k": "A"}, "marked right"),
    ({"o": ["red", "blue"], "k": "9" * 5000}, "doesn't exist"),
])
def test_keys_and_labels(tmp_path, capsys, row, expected):
    f = tmp_path / "t.json"
    f.write_text(json.dumps([{"q": "Q", **row}]), encoding="utf-8")
    assert main(["choices", str(f), "--question", "q", "--options", "o", "--key", "k", "--strict"]) == 1
    assert expected in capsys.readouterr().out


@pytest.mark.parametrize("names, texts, key, first", [("optionB,optionA,optionC", "blue,red,red", "A", "0"), ("option_2,option_1,option_3", "blue,red,red", "1", "1"),
                                                      ("seçenekB,seçenekA,seçenekC", "blue,red,red", "A", "0"), ("B,A,C", "B. blue,A. red,C. red", "A", "0")])
def test_columns_in_another_order(tmp_path, capsys, names, texts, key, first):
    f = tmp_path / "t.csv"
    f.write_text(f"q,{names},k\nQ,{texts},{key}\n", encoding="utf-8")
    assert main(["choices", str(f), "--question", "q", "--options", names, "--key", "k", "--first", first, "--strict"]) == 1
    assert "marked right" in capsys.readouterr().out


def test_dotless_i():
    q = ("a", "b")
    assert conflicts(("ISPARTA", q, 0), ("ısparta", q, 1)) == [(0, 1)] and conflicts(("sınır", q, 0), ("sinir", q, 1)) == []
    assert conflicts(("INCH", q, 0), ("inch", q, 1)) == [(0, 1)]


def test_the_other_copies_are_named():
    found = contradictions([Question("Q", ("a", "b"), k) for k in (0, 0, 1, 1)])
    assert [(f.rows, f.also) for f in found] == [((0, 2), (1, 3))]
