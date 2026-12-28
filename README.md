# grader-check

![tests](https://github.com/tunassahin/grader-check/actions/workflows/tests.yml/badge.svg)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25667383.svg)](https://doi.org/10.5281/zenodo.25667383)

When an AI model answers a thousand questions, a small program decides which answers are right. If that program is wrong, so is the score, and nobody notices. This tool tests the program, and it can also check the arithmetic in the answer key.

It takes 24 quantities from engineering, such as 87.97 N·m or 2.312 m², and writes each of them in up to 18 ways that are right: with a power of ten, in LaTeX, rounded, with a decimal comma, in kN·m instead of N·m. Then it writes up to 11 wrong replies that look right: the right number with the wrong unit, two answers at once, "less than 87.97". That makes 650 replies with a known verdict. A good grader accepts the first kind and refuses the second.

Write your own reply and see what four graders say at [tunasahin.com/projects/grader-check](https://tunasahin.com/projects/grader-check/).

## What came out

![which forms each grader gets right](https://raw.githubusercontent.com/tunassahin/grader-check/main/docs/graders.png)

| Grader | Right answers accepted | Right, in another unit | Wrong answers accepted |
|---|---|---|---|
| the reply contains the number | 70 % | 52 % | 66 % |
| last number, ±2 % | 70 % | 4 % | 37 % |
| last number, knows powers of ten | 89 % | 4 % | 36 % |
| gsm8k regex of lm-evaluation-harness 0.4.13 | 63 % | 4 % | 36 % |
| inspect-ai 0.3.298, `match(numeric=True)` | 60 % | 4 % | 36 % |
| math-verify 0.9.0 | 79 % | 52 % | 36 % |
| SciBench's `equiv`, ±5 % | 55 % | 52 % | 38 % |
| `units.py` in this repository | 98 % | 100 % | 0 % |

The percentages are shares of my list, where every form counts the same. How often a model writes in each form is another question, so they are no error rates of a benchmark.

The first seven compare numbers and ignore the unit. For a maths problem that is fine, and it is on purpose: math-verify strips units before it compares. For engineering it means that 87.97 kN·m passes for 87.97 N·m, a thousand times too much, in every one of them.

The other surprise is how many right answers they refuse. Three of the published ones fail on 88 N·m for 87.97 N·m, because they have no tolerance. "8.797 × 10¹" is a problem for almost everybody.

SciBench gives the model the unit in the question and takes ±5 %, so the reply "5 % off" passes there by design.

## The grader in this repository

`units.py` reads a number together with its unit, converts, and compares. It has three verdicts:

- right: 0.08797 kN·m is accepted for 87.97 N·m
- wrong: and it says why, for example "right number, wrong unit"
- unclear: "42 or 85", "less than 42", a unit it can't read such as "5 mOsm/kg", 1,234 where only 1.234 would fit, or 1.250 where only 1250 would. A person should look at these.

It knows the units of engineering and, since 0.3.0, the common ones of medicine. Those came from trying it on a few doses: 0.2.0 marks 5000 mcg wrong for 5 mg, and accepts 5 mEq/L for 5 mmol/L because it doesn't know the word. On 27 December 2026 a second check of the code found 13 mistakes that my list doesn't have: 0.2.0 reads 10³ m as 3 m, 1 234,5 mg as 1234 without a unit and 1 mg/5 mL as 1 mg, and `steps` lets 50% + 50% = 1% pass. They are fixed in 0.3.0 and in the tests, so please don't use an older version.

I wrote it and the list of replies, so 0 wrong answers on that list proves little. A better test are sentences that somebody else wrote. The [first SketchBench run](https://github.com/tunassahin/engineering-ai-evals/tree/main/results/gemini-3.5-flash-lite) has 300 replies of Gemini 3.5 Flash-Lite in which the two results are stated in prose and again in a last line that is easy to check. On 548 such sentences the reader agrees with the last line 545 times. In two of the other three the model gives two different values, and one sentence has no result in it. Against a reference that is 5 % off, or in MN instead of kN, it accepts none (`python studies/real_replies.py ../engineering-ai-evals results/gemini-3.5-flash-lite`).

That test wasn't blind: the first version stumbled over fractions, over "23.1875 (or 23.19)" and over "16 kN (at x = 2 m)", and I fixed those.

It also made me check the reader of my own benchmark. There, "ANSWER: 11,5; 22,75" was read as 11 and 5. No model had written that, so no result changes, but now it counts as unanswered.

## Test your own grader

Put a function into a file:

```python
def grade(reply, number, unit):          # "The torque is 88 N·m.", "87.97", "N·m"
    return number in reply
```

```bash
pip install grader-check       # Python 3.10 or newer, nothing else
grader-check my_grader.py --mistakes 5
grader-check my_grader.py --wrap "ANSWER: {answer}" --strict
grader-check                                                     # the built-in ones
```

```
right, in the unit that was asked for: accepted 70 %
  number and unit                      24 of 24
  rounded to three digits               1 of 24   <--
  power of ten                          7 of 24   <--
  ...
wrong: accepted 66 %
  right number, unit of another kind   24 of 24   <--
```

`--wrap` is the sentence around the answer, for graders that need `\boxed{...}` or a certain last line. `--strict` exits with 1 if a wrong reply gets through, so it can run in CI.

## Test the answer key

A grader can be right and the key wrong. Many keys are worked solutions, and a slip in them costs every model the point that solves the question correctly. `grader-check steps` reads the calculations written in the solutions, works them out again and compares:

```bash
grader-check steps key.jsonl --field answer      # also .csv, .json, or one solution as text
```

```
row 0: 1.887^(2.857) = 5.42   gives 6.13593
row 2: 2*8 = 24 hours   gives 16
4 steps read in 3 solutions: 2 add up, 2 don't, 0 differ by a power of ten or a factor of 60, 3600 or 3.6
```

It reads LaTeX and plain text, with powers, roots, fractions and units. Rounding is allowed for: 0.33 * 300 = 100 passes, 33 * 3 = 105 doesn't. If the two sides differ by a power of ten, 60, 3600 or 3.6, it may be a change of units (0.4 * 2 = 800 mm), so these are only counted; `--scale` prints them. Anything that can be read in two ways, such as 28 / 1/5 or 2L + 8 = 22, is left alone.

To see how often the checker itself is wrong, I ran it on the 8,792 worked solutions of [GSM8K](https://github.com/openai/grade-school-math), which other people wrote:

- It reads 26,049 calculations, about five of every six equals signs. The rest have letters in them or can't be read safely.
- It calls 23 of them off. Read one by one, 20 contain a slip, such as 4200+3000 = 8600 or 14*20 = 140, and 3 are loose notation ("Weeks 1-2 = 96 - 70").
- With one digit of a correct result changed so that it is more than 2 % off, it notices 97 % of 23,363 (`python studies/steps.py`, all numbers in [`studies/steps.json`](https://github.com/tunassahin/grader-check/blob/main/studies/steps.json)).

That test wasn't blind either: the first version took 2L + 8 = 22 for a calculation, and I fixed what I saw there. It finds slips in arithmetic only. A wrong formula worked out correctly looks fine to it.

New in 0.2.0.

## Does a multiple-choice test contradict itself?

`grader-check choices` needs to know nothing about the subject. It looks for four things: an option that is there twice, the same question with two different answers, a range that a spreadsheet turned into a date, and a key that points nowhere.

```bash
grader-check choices test.csv --question question --options a,b,c,d --key answer
grader-check choices test.jsonl --question passage,question --options options --key label     # one column with a list
```

This is part of the output for the 4,183 validation questions of [MedMCQA](https://huggingface.co/datasets/openlifescienceai/medmcqa), exam questions in medicine:

```
row 1406: the same option twice: 2 × 'Petechial rash', marked right
row 455 and 2966: same question, other answer: '20 mg doxycycline' or '60 mg doxycycline'
row 2014: a range turned into a date?: 3-Jan, 10-May, 15-Oct
4183 questions: 21 with an option twice (in 4 it is the right one), 1 pairs with conflicting keys, 5 with a date for a range, 0 keys that can't be used
```

If the right option is there twice, a model can pick the right words and lose the point. A person should read what it finds: two questions with the same text can belong to different pictures. It only sees contradictions, so a test that passes can still have a wrong key. I wrote the rules after finding these four by hand in MedMCQA. Then I ran it on the 19 multiple-choice files of [AGIEval](https://github.com/ruixiangcui/AGIEval) 1.1 (exams such as SAT and LSAT). It finds 10 questions with an option twice, and one question about a passage that is there twice, once with B marked right and once with A. All of them are also in [an audit that somebody else had already reported there](https://github.com/ruixiangcui/AGIEval/issues/31), which I read afterwards. That audit has much more, such as wrong answers that only show when you solve the question.

New in 0.3.0.

## Use the unit grader

```python
from gradercheck import grade
grade("The torque is 0.088 kN·m.", 87.97, "N·m")     # Verdict(kind='right', note='written in another unit')
```

In Turkish, Italian, German and many other languages the dot and the comma change places: 1.250,5 is 1250.5. Tell the grader if the replies are in such a language. The reference stays 1250:

```python
grade("Tork 1.250 N·m.", 1250, "N·m")                         # unclear, "right only with a dot for thousands"
grade("Tork 1.250 N·m.", 1250, "N·m", decimal_comma=True)     # right
grade("Tork 1,250 N·m.", 1250, "N·m", decimal_comma=True)     # unclear, "right only the English way"
```

21 of my 24 quantities have a decimal point. Written with a comma, 14 of them are accepted without this switch and 7 go to a person, because 2,976 could also be 2976. With it all 21 are accepted. Use it only for such a language: 2.976 µm is then 2976 µm, so it passes for 2.976 mm. Until 0.3.0 the first line above said "wrong", and 87{,}97 in LaTeX was read as 87 and 97.

New in 0.4.0.

It is also a scorer for [Inspect AI](https://inspect.aisi.org.uk), and since 27 December 2026 it is [in their list of extensions](https://github.com/UKGovernmentBEIS/inspect_ai/pull/7615). The target is the number with its unit:

```python
from gradercheck.inspect_scorer import quantity

Task(dataset=[Sample(input="Find the torque ...", target="87.97 N·m")], solver=generate(), scorer=quantity(tol=0.02))
```

A log that already exists can be scored again without asking the model:

```bash
inspect score logs/my-run.eval --scorer gradercheck/quantity --action append
```

For replies in a language with a decimal comma use `quantity(decimal_comma=True)`.

Next to the accuracy it reports `unclear`, the share of replies that a person should read. They count as incorrect until somebody does.

| File | Contents |
|---|---|
| [`gradercheck/cases.py`](https://github.com/tunassahin/grader-check/blob/main/gradercheck/cases.py) | the 24 quantities and the ways to write them |
| [`gradercheck/units.py`](https://github.com/tunassahin/grader-check/blob/main/gradercheck/units.py) | the grader that reads units |
| [`gradercheck/graders.py`](https://github.com/tunassahin/grader-check/blob/main/gradercheck/graders.py) | the simple graders |
| [`gradercheck/inspect_scorer.py`](https://github.com/tunassahin/grader-check/blob/main/gradercheck/inspect_scorer.py) | the unit grader as a scorer for Inspect AI |
| [`gradercheck/steps.py`](https://github.com/tunassahin/grader-check/blob/main/gradercheck/steps.py) | the check of worked solutions |
| [`gradercheck/check.py`](https://github.com/tunassahin/grader-check/blob/main/gradercheck/check.py) | counting |
| [`studies/`](https://github.com/tunassahin/grader-check/tree/main/studies) | the published graders and the real replies, with their results |

## How it is checked

300 tests. The conversion factors of the 24 quantities are compared with the unit table. 3,000 random quantities in random notation come back with the same value in SI units. Every right reply is also graded against all the other references, and none passes by accident. 3,000 random numbers written the Turkish way, such as 1.250,5, are read correctly, and not accepted against a reference that is 5 % off or a thousand times too big or small. A reply of tens of thousands of characters or an exponent like 10^99999 is graded without hanging or crashing. For the worked solutions, 3,000 random calculations are accepted with the right result and refused with a wrong one. The table above is computed in CI for the built-in graders; for the packages it is in [`studies/third_party.json`](https://github.com/tunassahin/grader-check/blob/main/studies/third_party.json), with the versions.

## Others have looked at this

For mathematics there is careful work on the same question, for example [From Accuracy to Robustness](https://arxiv.org/abs/2505.22203), which finds that rule-based verifiers rarely accept a wrong answer but refuse many right ones. I did not find a list for quantities with units, so I wrote one.

## Limits

- Plain numbers only. No ranges, vectors, matrices or formulas as answers.
- A joule and a newton metre are the same unit for the program.
- An unknown word after a number ("12 furlongs") is taken for text, not for a unit. With a slash in it ("12 furlongs/h") the reply is unclear.
- mEq/L against mmol/L is unclear: they are equal for K⁺ and not for Ca²⁺, and the program doesn't know the ion.
- It is made for marking test answers. Don't use it to check a real dose.
- 88 °C counts as another kind of unit than 361 K. The offset is not converted.

MIT licence.
