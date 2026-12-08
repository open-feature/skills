#!/usr/bin/env python3
"""Run skill evals with and without the skills installed, then grade the answers.

Each run is a fresh headless `claude -p` session (or `opencode run` or `copilot -p` with --agent)
in an empty temporary project, so the baseline cannot see this repository. The with-skill arm gets
every skill under skills/ copied into the project's skills directory and must trigger them on its
own, which also tests the descriptions. Web access is disabled in every arm to keep runs comparable;
--allow-docs lets every arm, but not the grader, fetch pages from openfeature.dev only.

Usage:
  bin/run-evals.py --model haiku --reps 3                 # all skills, both arms
  bin/run-evals.py --skill openfeature-go --model sonnet
  bin/run-evals.py --baseline-ref origin/main             # adds a third arm from a git ref
  bin/run-evals.py --model haiku --allow-docs             # every arm may fetch openfeature.dev
  bin/run-evals.py --agent opencode --model github-copilot/gpt-6-luna
  bin/run-evals.py --agent copilot --grader-agent copilot --model gpt-6-luna

opencode runs use --standalone with an empty config directory and Claude Code compatibility
off, so global rules, skills, and MCP servers stay out; the login under ~/.local/share is kept.
Copilot runs get an empty COPILOT_HOME and authenticate with COPILOT_GITHUB_TOKEN, GH_TOKEN, or
GITHUB_TOKEN, falling back to `gh auth token`. Grading uses Claude unless --grader-agent copilot.

Results land in local/skill-evals/<timestamp>-<model>[-docs]/ (gitignored): one directory per
eval, arm, and repetition with answer.md, run.json, and grading.json, plus summary.md.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_RULE = "WebFetch(domain:openfeature.dev)"
LOGIN_RETRIES = 3
# Sessions that start in the same instant can fail their credential check, so launches are spaced
# out. The number of sessions running at once matters much less.
START_GAP_S = 0.5
_start_lock = threading.Lock()
_last_start = 0.0


def wait_for_start_slot() -> None:
    global _last_start
    with _start_lock:
        delay = _last_start + START_GAP_S - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        _last_start = time.monotonic()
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
        wait_for_start_slot()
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


def run_claude(prompt: str, model: str, cwd: Path, allow_docs: bool) -> dict:
    events = claude(prompt, model, cwd, "Read,Skill,Glob,Grep", allow_docs)
    result = next((e for e in events if e.get("type") == "result"), {})
    tool_uses = [(b["name"], b["input"]) for e in events if e.get("type") == "assistant"
                 for b in e["message"]["content"] if b.get("type") == "tool_use"]
    usage = result.get("usage", {})
    return {
        "answer": result.get("result", ""), "error": result.get("is_error", True),
        "skills": {i.get("skill") or i.get("command", "") for n, i in tool_uses if n == "Skill"},
        "reads": {i.get("file_path", "") for n, i in tool_uses if n == "Read"},
        "fetches": {i.get("url", "") for n, i in tool_uses if n == "WebFetch"},
        "tokens": sum(usage.get(k, 0) for k in
                      ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
        "output_tokens": usage.get("output_tokens", 0),
        "cost_usd": result.get("total_cost_usd", 0),
        "duration_s": round(result.get("duration_ms", 0) / 1000, 1),
    }


def run_opencode(prompt: str, model: str, cwd: Path, allow_docs: bool) -> dict:
    # The project config denies everything but read-only tools. `question` would wait for a
    # user that headless runs do not have.
    webfetch = {"*": "deny", "https://openfeature.dev/*": "allow"} if allow_docs else "deny"
    (cwd / "opencode.json").write_text(json.dumps({"permission": {
        "bash": "deny", "edit": "deny", "task": "deny", "websearch": "deny", "question": "deny",
        "webfetch": webfetch}}))
    with tempfile.TemporaryDirectory() as config_home:
        # opencode takes its project directory from PWD, not the process cwd.
        env = dict(os.environ, PWD=str(cwd), XDG_CONFIG_HOME=config_home, OPENCODE_DISABLE_CLAUDE_CODE="1")
        start = time.time()
        wait_for_start_slot()
        try:
            out = subprocess.run(["opencode", "run", "--standalone", "--format", "json", "-m", model, prompt],
                                 cwd=cwd, env=env, capture_output=True, text=True,
                                 stdin=subprocess.DEVNULL, timeout=600).stdout
        except subprocess.TimeoutExpired:
            out = ""
        duration = time.time() - start
    events = []
    for line in out.splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    parts = [e.get("part", {}) for e in events]
    # Count only calls that succeeded: models also call skills that do not exist, and denied
    # fetches still appear as tool parts.
    tools = [(p.get("tool", ""), p["state"].get("input", {})) for p in parts
             if p.get("type") == "tool" and p.get("state", {}).get("status") == "completed"
             and not str(p["state"].get("output", "")).startswith("Error")]
    finishes = [p for p in parts if p.get("type") == "step-finish"]
    tokens = [p.get("tokens", {}) for p in finishes]
    # The answer is the last message's text, like Claude's result; earlier steps hold narration.
    texts = [p for p in parts if p.get("type") == "text"]
    last = texts[-1].get("messageID") if texts else None
    answer = "".join(p.get("text", "") for p in texts if p.get("messageID") == last).strip()
    errors = [str(e.get("error", {}).get("message", "")) for e in events if e.get("type") == "error"]
    return {
        "answer": answer,
        "error": bool(errors) or not finishes,
        "error_message": "; ".join(errors) or ("" if finishes else "no response"),
        "skills": {i.get("name") or i.get("id", "") for n, i in tools if n == "skill"},
        "reads": {i.get("filePath") or i.get("file_path", "") for n, i in tools if n == "read"},
        "fetches": {i.get("url", "") for n, i in tools if n == "webfetch"},
        "tokens": sum(t.get("input", 0) + t.get("output", 0) + t.get("reasoning", 0)
                      + t.get("cache", {}).get("read", 0) + t.get("cache", {}).get("write", 0) for t in tokens),
        "output_tokens": sum(t.get("output", 0) + t.get("reasoning", 0) for t in tokens),
        "cost_usd": sum(p.get("cost", 0) for p in finishes),
        "duration_s": round(duration, 1),
    }


def copilot(prompt: str, model: str, cwd: Path, tools: list[str], allow_docs: bool = False) -> list[dict]:
    # Only the listed tools exist for the model, and only they run without approval. File
    # access is limited to the project (not the rest of the temp directory, which holds the
    # other runs), and URLs outside --allow-url are refused headless.
    if allow_docs:
        tools = [*tools, "web_fetch"]
    cmd = ["copilot", "-p", prompt, "--model", model, "--output-format", "json", "--no-ask-user",
           "--no-custom-instructions", "--disable-builtin-mcps", "--no-auto-update", "--no-remote",
           "--disallow-temp-dir", f"--available-tools={','.join(tools)}", *[f"--allow-tool={t}" for t in tools]]
    if allow_docs:
        cmd.append("--allow-url=https://openfeature.dev")
    env = dict(os.environ)
    if not any(env.get(k) for k in ("COPILOT_GITHUB_TOKEN", "GH_TOKEN", "GITHUB_TOKEN")):
        # An empty COPILOT_HOME drops the stored login, so pass the gh CLI's token instead.
        gh = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
        env["COPILOT_GITHUB_TOKEN"] = gh.stdout.strip()
    with tempfile.TemporaryDirectory() as home:
        # An empty COPILOT_HOME keeps the user's config, skills, and MCP servers out.
        env["COPILOT_HOME"] = home
        # The JSON stream reports no input tokens; the OpenTelemetry spans do.
        otel = Path(home) / "otel.jsonl"
        env["COPILOT_OTEL_FILE_EXPORTER_PATH"] = str(otel)
        wait_for_start_slot()
        failure = None
        try:
            proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True,
                                  stdin=subprocess.DEVNULL, timeout=600)
            out = proc.stdout
            if proc.returncode:
                # Startup failures such as a rejected token go to stderr, not the JSON stream.
                failure = f"copilot exited {proc.returncode}: {proc.stderr.strip()[-500:] or 'no stderr'}"
        except subprocess.TimeoutExpired:
            out, failure = "", "copilot timed out"
        spans = otel.read_text().splitlines() if otel.exists() else []
    events = [{"type": "process.error", "data": {"message": failure}}] if failure else []
    for line in out.splitlines() + spans:
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return events


def copilot_answer(events: list[dict]) -> str:
    # The answer is the last top-level message, like Claude's result; earlier ones hold narration.
    messages = [e["data"] for e in events if e.get("type") == "assistant.message"
                and not e["data"].get("parentToolCallId") and e["data"].get("content")]
    return messages[-1]["content"].strip() if messages else ""


def run_copilot(prompt: str, model: str, cwd: Path, allow_docs: bool) -> dict:
    start = time.time()
    events = copilot(prompt, model, cwd, ["view", "glob", "rg", "skill"], allow_docs)
    duration = time.time() - start
    data = lambda kind: [e.get("data", {}) for e in events if e.get("type") == kind]
    # Count only calls that succeeded, matched to their start event for the arguments.
    done = {d.get("toolCallId") for d in data("tool.execution_complete") if d.get("success")}
    tools = [(d.get("toolName", ""), d.get("arguments") or {}) for d in data("tool.execution_start")
             if d.get("toolCallId") in done]
    usage = [e.get("attributes", {}) for e in events
             if e.get("attributes", {}).get("gen_ai.operation.name") == "invoke_agent"]
    errors = [d.get("message", "") for d in data("session.error") + data("process.error")]
    answer = copilot_answer(events)
    return {
        "answer": answer,
        "error": bool(errors) or not answer,
        "error_message": "; ".join(errors) or ("" if answer else "no response"),
        # The JSON stream has no skill.invoked event; the skill tool's argument names the skill.
        "skills": {i.get("skill", "") for n, i in tools if n == "skill"},
        "reads": {i.get("path", "") for n, i in tools if n == "view"},
        "fetches": {i.get("url", "") for n, i in tools if n == "web_fetch"},
        # Input tokens include cache reads, as in OpenAI usage.
        "tokens": sum(u.get("gen_ai.usage.input_tokens", 0) + u.get("gen_ai.usage.output_tokens", 0)
                      for u in usage),
        "output_tokens": sum(u.get("gen_ai.usage.output_tokens", 0) for u in usage),
        "cost_usd": 0,
        "duration_s": round(duration, 1),
    }


AGENTS = {"claude": (run_claude, ".claude"), "opencode": (run_opencode, ".opencode"),
          "copilot": (run_copilot, ".github")}
GRADER_DEFAULTS = {"claude": "sonnet", "copilot": "claude-sonnet-5.5"}


def grade(prompt: str, agent: str, model: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        if agent == "copilot":
            return copilot_answer(copilot(prompt, model, Path(tmp), ["view"]))
        events = claude(prompt, model, Path(tmp), None)
    return next((e.get("result", "") for e in events if e.get("type") == "result"), "")


def install_skills(project: Path, source: Path, agent: str) -> None:
    dest = project / AGENTS[agent][1] / "skills"
    dest.mkdir(parents=True)
    for skill in (source / "skills").iterdir():
        if (skill / "SKILL.md").exists():
            # copytree follows symlinks, which would copy files from outside the repository.
            if any(p.is_symlink() for p in skill.rglob("*")):
                raise SystemExit(f"{skill} contains a symlink")
            shutil.copytree(skill, dest / skill.name, ignore=shutil.ignore_patterns("evals"))


def run_one(job: dict) -> dict:
    out_dir: Path = job["out_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp)
        if job["skills_source"]:
            install_skills(project, job["skills_source"], job["agent"])
        res = AGENTS[job["agent"]][0](job["prompt"] + PROMPT_SUFFIX, job["model"], project, job["allow_docs"])

    triggered = sorted(res["skills"] - {""})
    fetched = sorted(res["fetches"] - {""})
    run = {
        "eval": job["eval_name"], "arm": job["arm"], "rep": job["rep"], "error": res["error"],
        "skills_triggered": triggered, "files_read": sorted({Path(r).name for r in res["reads"] if r}),
        "urls_fetched": fetched,
        **{k: res[k] for k in ("tokens", "output_tokens", "cost_usd", "duration_s")},
    }
    answer = res["answer"]
    (out_dir / "answer.md").write_text(answer)

    if run["error"] or not answer:
        run["passed"], run["total"] = 0, len(job["expectations"])
    else:
        text = grade(GRADER_PROMPT.format(
            prompt=job["prompt"], answer=answer,
            expectations="\n".join(f"{i}. {e}" for i, e in enumerate(job["expectations"], 1))),
            job["grader_agent"], job["grader_model"])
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
    global START_GAP_S
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skill", action="append", help="skill to evaluate (default: all)")
    ap.add_argument("--agent", choices=sorted(AGENTS), default="claude",
                    help="CLI that answers the evals")
    ap.add_argument("--model", default="haiku", help="model ID; provider/model for opencode")
    ap.add_argument("--grader-agent", choices=sorted(GRADER_DEFAULTS), default="claude",
                    help="CLI that grades the answers")
    ap.add_argument("--grader-model", help="default: sonnet for claude, claude-sonnet-5.5 for copilot")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--workers", type=int, default=16, help="evals run at once")
    ap.add_argument("--start-gap", type=float, default=START_GAP_S,
                    help="minimum seconds between session launches")
    ap.add_argument("--baseline-ref", help="git ref whose skills form a third arm")
    ap.add_argument("--allow-docs", action="store_true",
                    help="let every arm fetch openfeature.dev (the grader stays offline)")
    args = ap.parse_args()
    START_GAP_S = args.start_gap
    args.grader_model = args.grader_model or GRADER_DEFAULTS[args.grader_agent]

    for cli in {args.grader_agent, args.agent}:
        if shutil.which(cli) is None:
            print(f"{cli} CLI not found", file=sys.stderr)
            return 1

    if args.grader_agent == "claude":
        with tempfile.TemporaryDirectory() as tmp:
            check = claude("Reply with the single word ok", args.grader_model, Path(tmp), None)
        probe = next((e for e in check if e.get("type") == "result"), {"is_error": True, "result": "no response"})
        if probe.get("is_error"):
            print(f"claude CLI preflight failed: {probe.get('result')}\nRun `claude` and `/login`, then retry.",
                  file=sys.stderr)
            return 1
    probes = {(args.agent, args.model), (args.grader_agent, args.grader_model)}
    for agent, model in sorted(p for p in probes if p[0] != "claude"):
        with tempfile.TemporaryDirectory() as tmp:
            res = AGENTS[agent][0]("Reply with the single word ok", model, Path(tmp), False)
        if res["error"] or not res["answer"]:
            print(f"{agent} preflight failed for {model}: {res.get('error_message')}", file=sys.stderr)
            return 1

    arms = {"without_skill": None, "with_skill": ROOT}
    ref_dir = None
    if args.baseline_ref:
        ref_dir = Path(tempfile.mkdtemp())
        archive = subprocess.run(["git", "archive", args.baseline_ref, "skills"], cwd=ROOT,
                                 capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(ref_dir)], input=archive, check=True)
        arms["main_skill"] = ref_dir

    label = args.model.replace("/", "-")
    out_root = ROOT / "local" / "skill-evals" / f"{time.strftime('%Y%m%d-%H%M%S')}-{label}{'-docs' if args.allow_docs else ''}"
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
                                 "model": args.model, "grader_agent": args.grader_agent, "grader_model": args.grader_model,
                                 "allow_docs": args.allow_docs,
                                 "agent": args.agent,
                                 "out_dir": out_root / name / arm / f"rep{rep}"})

    print(f"{len(jobs)} runs -> {out_root}", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        runs = list(pool.map(run_one, jobs))
    summarize(runs, out_root / "summary.md",
              f"# Eval results: {args.model} ({args.agent}), {args.reps} reps, "
              f"graded by {args.grader_model} ({args.grader_agent}), "
              f"web {'openfeature.dev only' if args.allow_docs else 'off'}, {time.strftime('%Y-%m-%d')}")
    # bin/eval-report.py reads this to build the PR template's results table.
    (out_root / "results.json").write_text(json.dumps({
        "model": args.model, "agent": args.agent, "grader_model": args.grader_model,
        "grader_agent": args.grader_agent, "reps": args.reps, "allow_docs": args.allow_docs,
        "date": time.strftime("%Y-%m-%d"), "runs": runs}, indent=2))
    if ref_dir:
        shutil.rmtree(ref_dir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
