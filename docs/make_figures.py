"""Regenerate docs/graders.png from studies/third_party.json:  python docs/make_figures.py"""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
data = json.loads((ROOT / "studies/third_party.json").read_text())["graders"]
names = list(data)
forms = [(g, f) for g, f, _, _ in data[names[0]]["forms"]]
forms.sort(key=lambda x: ("as asked", "other unit", "wrong").index(x[0]))
INK, GOOD, BAD = "#1f2a33", "#2b6cb0", "#c2410c"                  # blue and orange: readable for colour-blind eyes
SHORT = {"contains the number": "contains\nthe number", "last number, ±2 %": "last number\n±2 %",
         "last number, knows powers of ten": "last number,\npowers of ten", "lm-eval, gsm8k flexible-extract": "lm-eval\ngsm8k regex",
         "inspect-ai, match(numeric=True)": "inspect-ai\nmatch(numeric)", "SciBench, ±5 %": "SciBench\nequiv, ±5 %", "units.py": "units.py\n(this repo)"}
fig, ax = plt.subplots(figsize=(11.5, 11))
y, ticks = 0.0, []
for i, (group, form) in enumerate(forms):
    if i and group != forms[i - 1][0]:
        y += 0.55
    ticks.append((y, form))
    for x, n in enumerate(names):
        k, total = next((k, t) for g, f, k, t in data[n]["forms"] if (g, f) == (group, form))
        ok = k / total if group != "wrong" else 1 - k / total         # share graded correctly
        a, colour = (ok, GOOD) if ok >= 0.5 else (1 - ok, BAD)
        ax.add_patch(plt.Rectangle((x + 0.03, y + 0.05), 0.94, 0.9, color=colour, alpha=0.10 + 0.72 * abs(2 * a - 1)))
        if 0 < ok < 1:
            ax.text(x + 0.5, y + 0.5, f"{100 * k / total:.0f} %", ha="center", va="center", fontsize=8.5, color="white" if abs(2 * a - 1) > 0.6 else INK)
    y += 1
groups = {}
for (yy, _), (g, _) in zip(ticks, forms):
    groups.setdefault(g, []).append(yy)
for g, label in (("as asked", "right answers, unit as asked"), ("other unit", "right, other unit"), ("wrong", "wrong answers")):
    ax.text(-3.05, (min(groups[g]) + max(groups[g]) + 1) / 2, label, rotation=90, ha="center", va="center", fontsize=10.5, color=INK, weight="bold")
ax.set_xlim(0, len(names))
ax.set_ylim(y, 0)
ax.set_yticks([t + 0.5 for t, _ in ticks], [f for _, f in ticks], fontsize=9.5)
ax.xaxis.tick_top()
ax.set_xticks([k + 0.5 for k in range(len(names))], [SHORT.get(n, n) for n in names], fontsize=9.5)
ax.tick_params(length=0)
for s in ax.spines.values():
    s.set_visible(False)
ax.text(len(names) / 2, y + 0.55, "blue: graded correctly   ·   orange: graded wrongly   ·   a number is the share that was accepted, if not all or none",
        ha="center", fontsize=9.5, color="#6b757d")
fig.subplots_adjust(left=0.33, right=0.99, top=0.93, bottom=0.04)
fig.savefig(ROOT / "docs/graders.png", dpi=140)
