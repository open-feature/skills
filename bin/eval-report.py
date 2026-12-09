#!/usr/bin/env python3
"""Render bin/run-evals.py results as the PR template's "Eval results" section.

Usage:
  bin/eval-report.py local/skill-evals/<run> [<run> ...]   # one directory per model
  bin/eval-report.py --max-drop 5 results/                 # exit 2 on a regression

Each directory holds the results.json that run-evals.py writes. Output is Markdown on stdout,
starting with a marker comment so CI can find and update its own PR comment. With --max-drop,
the exit status is 2 when the proposed skill's pass rate across all models falls more than that
many percentage points below the skill on main, so CI can block the pull request.
"""

import argparse
import json
import re
import sys
from pathlib import Path

MARKER = "<!-- run-evals -->"
ARMS = [("without_skill", "Skill withheld"), ("main_skill", "Skill on `main`"),
        ("with_skill", "Proposed skill")]


def safe(text: str) -> str:
    # Eval names come from the pull request; keep them to plain identifiers in the comment.
    return re.sub(r"[^A-Za-z0-9_.-]", "", text)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--max-drop", type=float, help="allowed pass-rate drop below main, in points")
    args = ap.parse_args()
    results = [json.loads(p.read_text()) for d in args.dirs for p in sorted(Path(d).rglob("results.json"))]
    if not results:
        return 1
    first = results[0]
    lines = [MARKER, "## Eval results", "",
             f"**Models and harness:** {', '.join(f'`{safe(r['model'])}` ({safe(r['agent'])})' for r in results)}, "
             f"graded by `{safe(first['grader_model'])}` ({safe(first['grader_agent'])}), "
             f"web {'openfeature.dev only' if first['allow_docs'] else 'off'}, {first['date']}", "",
             "| Arm | Model | Cases x reps | Pass | Fail | Pass rate | Avg tokens |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    rate = {}
    for arm, label in ARMS:
        for r in results:
            rs = [x for x in r["runs"] if x["arm"] == arm]
            if not rs:
                continue
            p, t = sum(x["passed"] for x in rs), sum(x["total"] for x in rs)
            rate[arm, r["model"]] = 100 * p / t
            cases = len({x["eval"] for x in rs})
            lines.append(f"| {label} | `{safe(r['model'])}` | {cases} x {r['reps']} | {p} | {t - p} | "
                         f"{p / t:.0%} | {sum(x['tokens'] for x in rs) // len(rs):,} |")

    # Per-eval detail, flagging cases where the proposed skill scored below main.
    arms = [a for a, _ in ARMS if any(x["arm"] == a for r in results for x in r["runs"])]
    lines += ["", "<details><summary>Per eval</summary>", "",
              "| Eval | Model | " + " | ".join(dict(ARMS)[a] for a in arms) + " |",
              "| --- | --- |" + " ---: |" * len(arms)]
    below = []
    for r in results:
        for name in sorted({x["eval"] for x in r["runs"]}):
            score = {}
            for a in arms:
                rs = [x for x in r["runs"] if x["eval"] == name and x["arm"] == a]
                score[a] = (sum(x["passed"] for x in rs), sum(x["total"] for x in rs))
            cells = [f"{p}/{t}" if t else "-" for p, t in score.values()]
            lines.append(f"| {safe(name)} | `{safe(r['model'])}` | " + " | ".join(cells) + " |")
            if "main_skill" in score and score["with_skill"][0] < score["main_skill"][0]:
                below.append(f"`{safe(name)}` on `{safe(r['model'])}`")
    lines += ["", "</details>", ""]
    lines.append("**Below `main`:** " + (", ".join(below) if below else "none"))
    errors = sum(x["error"] for r in results for x in r["runs"])
    if errors:
        lines.append(f"\n{errors} runs errored and count as failures.")
    failed = False
    if args.max_drop is not None:
        # One model's three reps swing by 10 points or more with identical skills, so the gate
        # pools every model and only lists the per-model drops.
        pooled = {}
        for arm in ("main_skill", "with_skill"):
            rs = [x for r in results for x in r["runs"] if x["arm"] == arm]
            if rs:
                pooled[arm] = 100 * sum(x["passed"] for x in rs) / sum(x["total"] for x in rs)
        if len(pooled) == 2:
            drop = pooled["main_skill"] - pooled["with_skill"]
            failed = drop > args.max_drop
            lines.append(f"\n**Regression check** (proposed may trail `main` by at most {args.max_drop:g} points "
                         f"across all models): {'failed' if failed else 'passed'}, "
                         f"{pooled['with_skill']:.0f}% against {pooled['main_skill']:.0f}% on `main`")
            behind = [f"`{safe(m)}` ({rate['main_skill', m] - rate['with_skill', m]:.0f} points)"
                      for a, m in rate if a == "main_skill" and ("with_skill", m) in rate
                      and rate["main_skill", m] - rate["with_skill", m] > 0]
            if behind:
                lines.append(f"\nBehind `main` per model, within run-to-run noise unless large: {', '.join(behind)}")
    print("\n".join(lines))
    return 2 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
