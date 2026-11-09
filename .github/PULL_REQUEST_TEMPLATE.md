## Summary

<!-- What changes, and why. Link the issue. -->

## Upstream sources

<!-- Spec sections or SDK README links that back each new or changed claim. -->

## Eval results

<!-- Required when a skill is added, or when a change can alter triggering or agent behavior.
     Otherwise write "Not applicable" and why. See CONTRIBUTING.md. -->

**Models (frontier and small) and harness:**

| Arm | Model | Cases x reps | Pass | Fail | Pass rate | Avg tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Skill withheld | | | | | | |
| Skill on `main` (existing skills only) | | | | | | |
| Proposed skill | | | | | | |

**What differed:**

**Transcripts or summary (sanitized):**

## Agent involvement

<!-- Note whether an AI agent authored this change. A human has reviewed it against upstream. -->

## Checklist

- [ ] `./bin/validate-skill.sh` and `./bin/check-skill-inventory.py` pass
- [ ] Claims verified against the specification or SDK README
- [ ] Vendor-neutral; examples use the in-memory provider or `<provider>`
- [ ] New skill registered in `marketplace.json`, the README, and the core skill's "SDK skills" table
- [ ] Commits signed off (`git commit -s`)
