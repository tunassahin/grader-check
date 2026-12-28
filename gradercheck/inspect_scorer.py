"""The unit grader as a scorer for Inspect AI.

    from gradercheck.inspect_scorer import quantity

    Task(dataset=[Sample(input="...", target="87.97 N·m")], solver=generate(), scorer=quantity())

or on a log you already have:

    inspect score logs/my-run.eval --scorer gradercheck/quantity

A right number in another correct unit counts, a right number with a wrong unit doesn't. A reply that
a person should read ("42 or 85") is scored as incorrect and counted by the metric `unclear`.
"""

from __future__ import annotations

from inspect_ai.scorer import CORRECT, INCORRECT, Metric, SampleScore, Score, Scorer, Target, accuracy, metric, scorer, stderr
from inspect_ai.solver import TaskState

from .units import final_part, grade, parse_quantity


@metric
def unclear() -> Metric:
    """Share of the replies that a person should read."""
    def share(scores: list[SampleScore]) -> float:
        return sum((s.score.metadata or {}).get("verdict") == "unclear" for s in scores) / len(scores) if scores else 0.0
    return share


@scorer(metrics=[accuracy(), stderr(), unclear()])
def quantity(tol: float = 0.02, need_unit: bool = False, decimal_comma: bool = False) -> Scorer:
    """Compare a number and its unit with the target.

    Args:
        tol: Relative tolerance.
        need_unit: Treat a right number without any unit as unclear.
        decimal_comma: The replies are in a language that writes 1.250,5 for 1250.5. The target stays 1250.5.
    """
    async def score(state: TaskState, target: Target) -> Score:
        verdict = None
        for text in target:
            v = grade(state.output.completion, *parse_quantity(text), tol=tol, need_unit=need_unit, decimal_comma=decimal_comma)
            if verdict is None or v.accepted or (v.kind == "unclear" and verdict.kind == "wrong"):
                verdict = v
            if v.accepted:
                break
        return Score(value=CORRECT if verdict.accepted else INCORRECT, answer=final_part(state.output.completion),
                     explanation=verdict.note or None, metadata={"verdict": verdict.kind, "note": verdict.note})
    return score
