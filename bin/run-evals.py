#!/usr/bin/env python3
"""Run skill evals with and without the skills installed, then grade the answers.

Each run is a fresh headless `claude -p` session in an empty temporary project, so the
baseline cannot see this repository. The with-skill arm gets every skill under skills/
copied into the project's .claude/skills/ and must trigger them on its own, which also
tests the descriptions. Web access is disabled in every arm to keep runs comparable;
--allow-docs lets every arm, but not the grader, fetch pages from openfeature.dev only.

Usage:
  bin/run-evals.py --model haiku --reps 3                 # all skills, both arms
  bin/run-evals.py --skill openfeature-go --model sonnet
  bin/run-evals.py --baseline-ref origin/main             # adds a third arm from a git ref
  bin/run-evals.py --model haiku --allow-docs             # every arm may fetch openfeature.dev

Results land in local/skill-evals/<timestamp>-<model>[-docs]/ (gitignored): one directory per
eval, arm, and repetition with answer.md, run.json, and grading.json, plus summary.md.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_RULE = "WebFetch(domain:openfeature.dev)"
LOGIN_RETRIES = 3
PROMPT_SUFFIX = (
    "\n\nThere is no existing code in this directory. Answer inline, including any code. "
    "Do not create or edit files."
)
GRADER_PROMPT = """You are grading an AI assistant's answer against a list of expectations.
For each expectation decide whether the answer clearly satisfies it. Be strict: a vague or
partial match fails. Reply with only a JSON array, one object per expectation, in order:
[{{"text": "<expectation>", "passed": true|false, "evidence": "<short quote or reason>"}}]

TASK GIVEN TO THE ASSISTANT:
{prompt}

EXPECTATIONS:
{expectations}

ASSISTANT'S ANSWER:
{answer}
"""


def claude(prompt: str, model: str, cwd: Path, tools: str | None,
           allow_docs: bool = False) -> list[dict]:
    # A disallow rule overrides any allow rule, so WebFetch leaves the deny list when docs are
    # allowed. Headless sessions refuse tools that are not allowed, so other hosts stay blocked.
    denied = "WebSearch,Bash,Write,Edit,NotebookEdit,Agent"
    if allow_docs:
        tools = f"{tools},{DOCS_RULE}" if tools else DOCS_RULE
    else:
        denied = "WebFetch," + denied
    cmd = ["claude", "-p", prompt, "--model", model, "--setting-sources", "project",
           "--output-format", "stream-json", "--verbose", "--disallowedTools", denied]
    if tools:
        cmd += ["--allowedTools", tools]
    # Under parallel load a session can fail its credential check at startup and exit before
    # making any request. Retry those so they are not graded as zero.
    for attempt in range(LOGIN_RETRIES + 1):
        out = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                             stdin=subprocess.DEVNULL, timeout=600)
        events = []
        for line in out.stdout.splitlines():
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                pass
        result = next((e for e in events if e.get("type") == "result"), {})
        if not (result.get("is_error") and "Not logged in" in str(result.get("result", ""))):
            break
        time.sleep(2 * (attempt + 1))
    return events


def install_skills(project: Path, source: Path) -> None:
    dest = project / ".claude" / "skills"
    dest.mkdir(parents=True)
    for skill in (source / "skills").iterdir():
        if (skill / "SKILL.md").exists():
            shutil.copytree(skill, dest / skill.name, ignore=shutil.ignore_patterns("evals"))


def run_one(job: dict) -> dict:
    out_dir: Path = job["out_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp)
        if job["skills_source"]:
            install_skills(project, job["skills_source"])
        events = claude(job["prompt"] + PROMPT_SUFFIX, job["model"], project, "Read,Skill,Glob,Grep",
                        job["allow_docs"])

    result = next((e for e in events if e.get("type") == "result"), {})
    tool_uses = [b for e in events if e.get("type") == "assistant"
                 for b in e["message"]["content"] if b.get("type") == "tool_use"]
    triggered = sorted({b["input"].get("skill") or b["input"].get("command", "")
                        for b in tool_uses if b["name"] == "Skill"})
    reads = sorted({Path(b["input"].get("file_path", "")).name
                    for b in tool_uses if b["name"] == "Read"})
    fetched = sorted({b["input"].get("url", "") for b in tool_uses if b["name"] == "WebFetch"})
    usage = result.get("usage", {})
    run = {
        "eval": job["eval_name"], "arm": job["arm"], "rep": job["rep"],
        "error": result.get("is_error", True),
        "skills_triggered": triggered, "files_read": reads, "urls_fetched": fetched,
        "tokens": sum(usage.get(k, 0) for k in
                      ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
        "output_tokens": usage.get("output_tokens", 0),
        "cost_usd": result.get("total_cost_usd", 0),
        "duration_s": round(result.get("duration_ms", 0) / 1000, 1),
    }
    answer = result.get("result", "")
    (out_dir / "answer.md").write_text(answer)

    if run["error"] or not answer:
        run["passed"], run["total"] = 0, len(job["expectations"])
    else:
        with tempfile.TemporaryDirectory() as tmp:
            g_events = claude(GRADER_PROMPT.format(
                prompt=job["prompt"], answer=answer,
                expectations="\n".join(f"{i}. {e}" for i, e in enumerate(job["expectations"], 1))),
                job["grader_model"], Path(tmp), None)
        text = next((e.get("result", "") for e in g_events if e.get("type") == "result"), "")
        try:
            grades = json.loads(text[text.index("["): text.rindex("]") + 1])
        except ValueError:
            grades = [{"text": e, "passed": False, "evidence": "grader output unparseable"}
                      for e in job["expectations"]]
        (out_dir / "grading.json").write_text(json.dumps({"expectations": grades}, indent=2))
        run["passed"] = sum(1 for g in grades if g.get("passed"))
        run["total"] = len(job["expectations"])

    (out_dir / "run.json").write_text(json.dumps(run, indent=2))
    print(f"{run['eval']:<32} {run['arm']:<14} rep{run['rep']}  "
          f"{run['passed']}/{run['total']}  skills={','.join(triggered) or '-'}  fetches={len(fetched)}",
          flush=True)
    return run


def summarize(runs: list[dict], path: Path, header: str) -> None:
    arms = sorted({r["arm"] for r in runs})
    lines = [header, "", "| Arm | Runs | Expectations passed | Pass rate | Avg tokens | Avg seconds | Errors |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for arm in arms:
        rs = [r for r in runs if r["arm"] == arm]
        p, t = sum(r["passed"] for r in rs), sum(r["total"] for r in rs)
        lines.append(f"| {arm} | {len(rs)} | {p}/{t} | {p / t:.0%} | "
                     f"{sum(r['tokens'] for r in rs) // len(rs):,} | "
                     f"{sum(r['duration_s'] for r in rs) / len(rs):.0f} | {sum(r['error'] for r in rs)} |")
    lines += ["", "| Eval | " + " | ".join(arms) + " | Skills triggered (with_skill) |",
              "|---|" + "---:|" * len(arms) + "---|"]
    for name in sorted({r["eval"] for r in runs}):
        cells = []
        for arm in arms:
            rs = [r for r in runs if r["eval"] == name and r["arm"] == arm]
            cells.append(f"{sum(r['passed'] for r in rs)}/{sum(r['total'] for r in rs)}")
        trig = sorted({s for r in runs if r["eval"] == name and r["arm"] == "with_skill"
                       for s in r["skills_triggered"]})
        lines.append(f"| {name} | " + " | ".join(cells) + f" | {', '.join(trig) or 'none'} |")
    path.write_text("\n".join(lines) + "\n")
    print("\n" + "\n".join(lines))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skill", action="append", help="skill to evaluate (default: all)")
    ap.add_argument("--model", default="haiku")
    ap.add_argument("--grader-model", default="sonnet")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--baseline-ref", help="git ref whose skills form a third arm")
    ap.add_argument("--allow-docs", action="store_true",
                    help="let every arm fetch openfeature.dev (the grader stays offline)")
    args = ap.parse_args()

    if shutil.which("claude") is None:
        print("claude CLI not found", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        check = claude("Reply with the single word ok", args.model, Path(tmp), None)
    probe = next((e for e in check if e.get("type") == "result"), {"is_error": True, "result": "no response"})
    if probe.get("is_error"):
        print(f"claude CLI preflight failed: {probe.get('result')}\nRun `claude` and `/login`, then retry.",
              file=sys.stderr)
        return 1

    arms = {"without_skill": None, "with_skill": ROOT}
    ref_dir = None
    if args.baseline_ref:
        ref_dir = Path(tempfile.mkdtemp())
        archive = subprocess.run(["git", "archive", args.baseline_ref, "skills"], cwd=ROOT,
                                 capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(ref_dir)], input=archive, check=True)
        arms["main_skill"] = ref_dir

    out_root = ROOT / "local" / "skill-evals" / f"{time.strftime('%Y%m%d-%H%M%S')}-{args.model}{'-docs' if args.allow_docs else ''}"
    jobs = []
    for evals_file in sorted((ROOT / "skills").glob("*/evals/evals.json")):
        data = json.loads(evals_file.read_text())
        if args.skill and data["skill_name"] not in args.skill:
            continue
        for ev in data["evals"]:
            name = f"{data['skill_name']}--{ev['name']}"
            for arm, source in arms.items():
                for rep in range(1, args.reps + 1):
                    jobs.append({"eval_name": name, "arm": arm, "rep": rep, "prompt": ev["prompt"],
                                 "expectations": ev["expectations"], "skills_source": source,
                                 "model": args.model, "grader_model": args.grader_model, "allow_docs": args.allow_docs,
                                 "out_dir": out_root / name / arm / f"rep{rep}"})

    print(f"{len(jobs)} runs -> {out_root}", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        runs = list(pool.map(run_one, jobs))
    summarize(runs, out_root / "summary.md",
              f"# Eval results: {args.model}, {args.reps} reps, graded by {args.grader_model}, "
              f"web {'openfeature.dev only' if args.allow_docs else 'off'}, {time.strftime('%Y-%m-%d')}")
    if ref_dir:
        shutil.rmtree(ref_dir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
