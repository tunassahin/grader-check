"""The scorer in a real Inspect run, with replies that are played back."""

import subprocess
import sys

import pytest

from gradercheck import REFERENCES, parse_quantity
from gradercheck.units import grade


def test_a_reference_as_text():
    assert parse_quantity("87.97 N·m") == (87.97, "N·m")
    assert parse_quantity("42") == (42.0, "")
    assert parse_quantity("1.5e3 W/(m²·K)")[0] == 1500
    for r in REFERENCES:
        number, unit = parse_quantity(f"{r.text} {r.unit}")
        assert number == r.value and grade(f"{r.text} {r.unit}", number, unit).accepted
    for bad in ("", "about 42 N", "1,234 mm", "42 or 85 N", "42 furlongs"):
        with pytest.raises(ValueError):
            parse_quantity(bad)


REPLIES = [("87.97 N·m", "The torque is 0.088 kN·m.", "C", "right"),
           ("87.97 N·m", "The torque is 87.97 kN·m.", "I", "wrong"),
           ("87.97 N·m", "It is 87.97 or 175.9 N·m.", "I", "unclear"),
           ("87.97 N·m", "ANSWER: 8.797 × 10¹ N·m", "C", "right"),
           (["87.97 N·m", "-87.97 N·m"], "$\\boxed{-88\\ \\text{N·m}}$", "C", "right")]


def run(tmp_path, scorer):
    inspect_ai = pytest.importorskip("inspect_ai")
    from inspect_ai.dataset import Sample
    from inspect_ai.model import ModelOutput, ModelUsage, get_model
    outputs = [ModelOutput.from_content("mockllm/model", r) for _, r, *_ in REPLIES]
    for o in outputs:
        o.usage = ModelUsage(input_tokens=1, output_tokens=1, total_tokens=2)       # else it downloads a tokenizer to count
    model = get_model("mockllm/model", custom_outputs=outputs)
    task = inspect_ai.Task(dataset=[Sample(input="Find the torque.", target=t) for t, *_ in REPLIES], scorer=scorer)
    return inspect_ai.eval(task, model=model, log_dir=str(tmp_path), display="none", max_connections=1, max_samples=1)[0]


def test_the_scorer(tmp_path):
    pytest.importorskip("inspect_ai")
    from gradercheck.inspect_scorer import quantity
    log = run(tmp_path, quantity())
    assert log.status == "success"
    got = [(s.scores["quantity"].value, s.scores["quantity"].metadata["verdict"]) for s in log.samples]
    assert got == [(v, k) for *_, v, k in REPLIES]
    metrics = log.results.scores[0].metrics
    assert metrics["accuracy"].value == pytest.approx(3 / 5) and metrics["unclear"].value == pytest.approx(1 / 5)


def test_an_old_log_can_be_scored_again_by_name(tmp_path):
    """inspect score <log> --scorer gradercheck/quantity, which needs the package to be installed."""
    pytest.importorskip("inspect_ai")
    from importlib.metadata import PackageNotFoundError, version
    try:
        version("grader-check")
    except PackageNotFoundError:
        pytest.skip("grader-check isn't installed")
    from inspect_ai.log import read_eval_log
    from inspect_ai.scorer import match
    log = run(tmp_path, match(numeric=True))
    assert log.samples[0].scores["match"].value == "I"         # 0.088 kN·m for 87.97 N·m
    out = tmp_path / "again.eval"
    # run it from another folder, so that Python finds the installed package and not the copy in this one
    p = subprocess.run([sys.executable, "-m", "inspect_ai", "score", log.location, "--scorer", "gradercheck/quantity",
                        "--action", "append", "--output-file", str(out)], capture_output=True, text=True, cwd=tmp_path)
    assert p.returncode == 0, p.stdout + p.stderr
    again = read_eval_log(str(out))
    name = next(k for k in again.samples[0].scores if "quantity" in k)
    assert [s.scores[name].value for s in again.samples] == [v for *_, v, _ in REPLIES]
