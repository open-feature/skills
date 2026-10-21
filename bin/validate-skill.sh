#!/usr/bin/env bash
# Validate skills against the Agent Skills spec plus this repository's house rules.
#
# Spec conformance (frontmatter YAML, name, description length, allowed keys) is
# delegated to skills-ref, pinned in bin/skills-ref.requirement. Locally the
# spec check is skipped with a warning when skills-ref is missing; in CI it is required.
#
# House rules checked here:
#   - SKILL.md exists and the skill name starts with "openfeature"
#   - SKILL.md < 200 lines, each references/*.md < 150 lines
#   - no vendor names from bin/vendor-denylist.txt under skills/
#
# Usage: bin/validate-skill.sh [skill-directory ...]   (default: every skill)
set -euo pipefail

MAX_SKILL_LINES=200
MAX_REF_LINES=150

REQUESTED=()
for arg in "$@"; do
  case "$arg" in
    /*) REQUESTED+=("${arg%/}") ;;
    *) REQUESTED+=("${PWD}/${arg%/}") ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [ ${#REQUESTED[@]} -eq 0 ]; then
  for d in skills/*/; do REQUESTED+=("${REPO_ROOT}/${d%/}"); done
fi

HAVE_REF=1
if ! command -v skills-ref >/dev/null 2>&1; then
  HAVE_REF=0
  if [ -n "${CI:-}" ]; then
    echo "FAIL: skills-ref not found. Install: uv tool install \"\$(cat bin/skills-ref.requirement)\"" >&2
    exit 1
  fi
  echo "WARN: skills-ref not found; skipping spec conformance. Install: uv tool install \"\$(cat bin/skills-ref.requirement)\"" >&2
fi

fail=0
err() { echo "FAIL: $*" >&2; fail=1; }

for dir in "${REQUESTED[@]}"; do
  name="$(basename "$dir")"
  [ -f "$dir/SKILL.md" ] || { err "$name: SKILL.md missing"; continue; }
  case "$name" in openfeature*) ;; *) err "$name: skill names must start with 'openfeature'" ;; esac

  if [ "$HAVE_REF" -eq 1 ]; then
    skills-ref validate "$dir" || fail=1
  fi

  lines=$(wc -l < "$dir/SKILL.md")
  [ "$lines" -lt "$MAX_SKILL_LINES" ] || err "$name: SKILL.md has $lines lines (limit $MAX_SKILL_LINES); move detail to references/"

  if [ -d "$dir/references" ]; then
    for ref in "$dir"/references/*.md; do
      [ -e "$ref" ] || continue
      lines=$(wc -l < "$ref")
      [ "$lines" -lt "$MAX_REF_LINES" ] || err "$name: $(basename "$ref") has $lines lines (limit $MAX_REF_LINES)"
    done
  fi

  while IFS= read -r vendor; do
    case "$vendor" in ''|'#'*) continue ;; esac
    if hits=$(grep -rniF --include='*.md' --include='*.json' -- "$vendor" "$dir"); then
      err "$name: vendor name '$vendor' found:"; echo "$hits" >&2
    fi
  done < bin/vendor-denylist.txt
done

[ "$fail" -eq 0 ] && echo "OK: ${#REQUESTED[@]} skill(s) valid"
exit "$fail"
