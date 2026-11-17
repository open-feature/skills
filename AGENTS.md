# AGENTS.md

Guidance for AI coding agents working in this repository. `CLAUDE.md` is a symlink to this file.

## Repository purpose

A catalog of [Agent Skills](https://agentskills.io/specification) for OpenFeature, aimed at
agents that integrate OpenFeature into application code. Nearly every change is to Markdown or
JSON that agents consume. A change is correct when the skill is accurate against upstream,
well-scoped, vendor-neutral, cheap in tokens, and registered everywhere it needs to be.

## Scope

In scope: core concepts, provider registration, evaluation context, evaluation, hooks, events,
tracking, shutdown, client versus server SDKs, testing, and per-SDK language mechanics.

Out of scope: managing flags in a flag management system, vendor-specific provider
configuration, and provider authoring. Do not add them.

## Architecture

- `skills/openfeature/` is the core skill. `SKILL.md` lists commonly missed behavior and routes
  to `references/<topic>.md`. Concepts live here and nowhere else.
- `skills/openfeature-<lang>/` are SDK skills. They hold language mechanics and pitfalls only,
  and refer to the core skill by name for concepts.
- `skills/<name>/evals/evals.json` holds eval cases: a prompt plus expectations a grader checks.
- The core `SKILL.md` opens with a short workflow (paradigm, existing conventions, provider
  skill, references). Keep it ahead of the facts so agents orient before they read.
- `docs/provider-skills.md` defines the split with provider skills. Keep it consistent with the
  "Provider skills" section of the core `SKILL.md`.

## Content rules

Automated by `bin/validate-skill.sh` and `bin/check-skill-inventory.py`:

- Directory name equals the `name:` field. Names start with `openfeature`.
- Frontmatter is valid YAML with only spec-allowed keys; `description` is at most 1024 characters.
- `SKILL.md` is under 200 lines and each reference under 150. Split the file when it outgrows that.
- Every skill appears in `.claude-plugin/marketplace.json` and the README "Available skills" table.
- No vendor names from `bin/vendor-denylist.txt` appear under `skills/`.

Enforced in review:

- Every behavioral claim traces to the specification or the SDK docs on openfeature.dev, or the
  SDK README where the site has no page. Cite the section in the reference's `Source:` line.
  Verify against upstream before writing; do not rely on memory.
- Separate facts from guidance. Guidance goes under a "Recommended practice" heading and
  reflects positions the OpenFeature project already publishes.
- Prefer a fetch table pointing at upstream over copied API surface. Inline only what is stable
  and commonly wrong.
- Fetch tables point at the Markdown pages on openfeature.dev (`<page>.md`, indexed in
  `https://openfeature.dev/llms.txt`). Link GitHub only for content the site does not publish,
  such as contrib repositories.
- Earn the tokens. A frontier model already handles the well-known cases (readiness races, the
  no-throw rule, static context, hook data). The skills add most where behavior is
  provider-defined, where the project holds a position (per-flag accessors, least-surprise
  defaults, provider skill handoff), where an API changed recently, and for smaller models, which
  still mock the client and miss error codes. Weigh new content against that list.
- Write for the agent. Use the imperative for steps, explain why a rule exists so the agent can
  apply it to cases the text does not cover, and avoid absolute commands in capitals.
- Examples steer behavior more than prose. An example that omits an argument teaches agents to
  omit it, so keep examples complete for the common case (context passed, readiness awaited).
- Guidance that trades off against another concern states the boundary. "Evaluate at the point
  of use" also needs "once per operation that must stay consistent".
- Fetch instructions are conditional. Tell agents when a fetch pays off (writing code against a
  version-sensitive API) so conceptual questions do not cost a page download.
- The `description` is the trigger surface, and agents under-trigger. Name the imports and
  identifiers that signal relevance, include the plain-language phrasing ("feature flag"), and
  state what the skill is not for.
- Examples use the in-memory provider or a `<provider>` placeholder.

## Evals

- `skills/<name>/evals/evals.json` follows the skill-creator schema: `skill_name`, then `evals`
  with integer `id`, `name`, `prompt`, `expected_output`, `files`, and `expectations`.
  `bin/check-skill-inventory.py` checks the required fields.
- Expectations are objectively checkable statements. At least one per eval targets something
  the baseline gets wrong; an eval every arm passes measures nothing.
- Run evals on a frontier model and a small model. In November 2026 (10 skills, 50 cases, 3 reps
  per arm) the skills raised the pass rate from 65% to 98% on Sonnet and from 50% to 96% on Haiku,
  at roughly twice the tokens per run.
- Agents rarely open references. In the November 2026 runs Haiku read a reference in 3 of 150
  with-skill sessions and Sonnet in 4, even with an explicit instruction. `SKILL.md` therefore
  carries the fix for each top failure mode inline, and references hold depth. Do not move a
  behavior-changing rule into a reference only.
- Measure triggering with `bin/run-evals.py`, which installs real skills and reports which ones
  fired (144 of 150 sessions on Haiku and 130 of 150 on Sonnet in November 2026). The
  skill-creator description optimizer registers the skill as a slash command and scored every
  description variant at under 25% recall, including ones that trigger reliably as skills, so its
  scores do not transfer here.
- Keep expectations atomic. One that bundles two requirements fails when either is missing and
  hides which one. Do not test whether a term was mentioned; test what the answer does.
- Eval prompts name OpenFeature or show an import. A prompt that omits both tests nothing.
- Compare cost as well as pass rate. With-skill runs used roughly 4k to 15k more tokens than
  baseline, mostly from README fetches.
- `bin/run-evals.py` runs every eval with and without the skills in isolated headless sessions,
  grades the answers, and reports pass rate, tokens, and which skills triggered. Output goes to
  `local/skill-evals/` (gitignored). When running evals another way, keep baseline agents out of
  this repository, or they find the skills on disk.
- The [`skill-creator`](https://github.com/anthropics/skills/tree/main/skills/skill-creator)
  skill provides the runner, grader, and review viewer.

## Workflow

1. Work on a feature branch. Commits follow Conventional Commits with the skill as scope
   (`feat(openfeature-go): ...`) and require DCO sign-off (`git commit -s`).
2. Run the gates: `./bin/validate-skill.sh` and `./bin/check-skill-inventory.py`.
3. Run the evals for every change under `skills/` or to `bin/run-evals.py`, and include the
   results in the PR. Wording fixes and factual corrections count: they change what agents answer.
   Run the full suite on a frontier and a small model, using full model IDs rather than aliases so
   the PR records the version, for example
   `bin/run-evals.py --model claude-haiku-5-5 --reps 3 --baseline-ref origin/main`. Run one model
   at a time; parallel runs make child sessions fail their login check. Fill in the PR template's
   "Eval results" table with every arm for both models, and under "What differed" explain each
   eval where the change scored below `main`. Write "Not applicable" only for changes outside
   `skills/` and the eval harness. See the "Evals" section above and `CONTRIBUTING.md`.
4. Sweep for stale references: README table, `marketplace.json`, cross-references in
   other skills, `docs/provider-skills.md`.
