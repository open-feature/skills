# Contributing

A skill costs context-window tokens in every session that loads it, so each line has to earn
its place. This guide covers what belongs in the repository, how to add or change a skill, and
the evidence a change needs.

Participation follows the [CNCF Code of Conduct](https://github.com/cncf/foundation/blob/main/code-of-conduct.md).
Commits require [DCO](https://developercertificate.org/) sign-off: `git commit -s`.

## Scope

These skills help agents integrate OpenFeature into applications. Managing flags in a flag
management system, vendor-specific provider configuration, and provider authoring are out of
scope. Vendor-specific guidance belongs in a provider skill; see [`docs/provider-skills.md`](docs/provider-skills.md).

## Content standards

- **Accurate.** Every behavioral claim traces to the [specification](https://github.com/open-feature/spec)
  or the SDK docs on [openfeature.dev](https://openfeature.dev/llms.txt), falling back to the SDK
  README where the site has no page. Verify against upstream before writing and cite the section
  in the reference's `Source:` line.
- **Non-obvious.** Include what a capable model gets wrong without the skill. Leave out generic
  feature-flag advice and anything the SDK docs already make plain.
- **Vendor-neutral.** No vendor names, no vendor links. Examples use the in-memory provider or a
  `<provider>` placeholder. `bin/vendor-denylist.txt` backs this with a check.
- **Token-efficient.** Tables and short lists over prose. Fetch tables pointing at upstream over
  copied API surface. Fetch tables use the Markdown pages on openfeature.dev, and link GitHub
  only for content the site does not publish. `SKILL.md` stays under 200 lines and each
  reference under 150.
- **Facts and guidance kept apart.** Guidance sits under a "Recommended practice" heading and
  reflects positions the OpenFeature project already publishes.

## Adding an SDK skill

Open an issue first to agree on scope. Then:

1. Create `skills/openfeature-<lang>/SKILL.md`. Follow `openfeature-go` as the template: a
   description with concrete trigger identifiers, language mechanics and pitfalls, a testing
   section, and a sources-of-truth table pointing at the SDK's openfeature.dev page. Refer to the
   `openfeature` skill for concepts.
2. Add `evals/evals.json` with at least three cases drawn from mistakes observed in that language.
3. Register the skill in `.claude-plugin/marketplace.json`, the README "Available skills" table,
   and the "SDK skills" table in `skills/openfeature/SKILL.md`.

The [`skill-creator`](https://github.com/anthropics/skills/tree/main/skills/skill-creator) skill
helps with scaffolding and with running evals.

## Validation

```bash
uv tool install "$(cat bin/skills-ref.requirement)"   # once
./bin/validate-skill.sh
./bin/check-skill-inventory.py
```

CI runs both.

## Eval evidence

A PR that adds a skill, or changes when a skill triggers or what an agent does with it, includes
eval results. Typo and link fixes outside frontmatter do not need them.

1. Use the cases in the skill's `evals/evals.json`, adding cases for the behavior being changed.
   Each case needs at least one expectation the baseline fails; a case every arm passes measures
   nothing.
2. Run each case at least three times per arm in fresh sessions, with the same model, harness,
   and tool access: once with the skill withheld and once with the proposed skill. Cover a frontier
   model and a small model, since the skills help small models most. For a change
   to an existing skill, add a third arm with the skill as it ships on `main` to catch regressions.
3. Report pass counts and token cost per arm in the PR template, name the models and harness, and
   keep genuine failures in the results.

`bin/run-evals.py` automates this with the Claude Code CLI. Each run is a headless session in an
empty project, the with-skill arm must trigger the skills on its own, and a second model grades
the answers against the expectations:

```bash
./bin/run-evals.py --model haiku --reps 3
./bin/run-evals.py --model sonnet --reps 3 --baseline-ref origin/main
./bin/run-evals.py --model haiku --reps 3 --allow-docs
```

Web access is off by default, which measures the skill content alone. `--allow-docs` lets every
arm fetch openfeature.dev and nothing else, so the baseline is an agent that can read the docs
and the fetch tables get exercised. The grader stays offline. Results then depend on the live
site, so report the run date. Report a change to fetch tables or fetch instructions with an
`--allow-docs` run.

`--agent opencode` runs the same arms through [opencode](https://opencode.ai), for models outside
Claude, with `--model <provider>/<model>` (for example `github-copilot/gpt-6-luna`). Each session
gets an empty config directory, so global rules, skills, and MCP servers stay out. Grading still
uses Claude.

`--agent copilot` runs the arms through the [Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli),
and `--grader-agent copilot` grades with it too, so no Anthropic login is needed. Maintainers can
run the same evals in CI: adding the `run-evals` label to a pull request starts
`.github/workflows/evals.yml` once a reviewer of the `evals` environment approves it. It runs the
changed skills' evals on Claude Haiku and Sonnet and GPT-6 Luna and GPT-6.1 Terra, billed to the organization's Copilot, and
posts the results table from the PR template as a comment. The check fails when the proposed
skills' pass rate on any model falls more than 5 points below `main`.

Results, including `summary.md`, land under `local/skill-evals/`. Other harnesses are welcome;
hold the same conditions across arms.

A comparison that shows no difference means the content is not earning its tokens. Rework or
drop it. A change that reduces tokens while holding pass rates is a valid result; say how it was
measured.

Sanitize transcripts before linking them. Remove credentials, customer data, and private
repository content, or provide a summary instead.

## AI-assisted contributions

Agent-authored PRs are welcome. A human opens the PR, reviews the content against upstream, and
responds to review. Note agent involvement in the PR description.

## Commit messages

[Conventional Commits](https://www.conventionalcommits.org/) with the skill as optional scope:
`feat(openfeature-java): add skill`, `fix(openfeature): correct hook ordering`.
