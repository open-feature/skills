#!/usr/bin/env python3
"""Check that skills/, .claude-plugin/marketplace.json, and README.md list the same skills."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    on_disk = {p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")}

    marketplace = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    registered = {}
    for plugin in marketplace["plugins"]:
        registered[plugin["name"]] = plugin["source"]

    readme = (ROOT / "README.md").read_text()
    in_readme = set(re.findall(r"\]\(skills/([a-z0-9-]+)/SKILL\.md\)", readme))

    errors = []
    for name in sorted(on_disk - registered.keys()):
        errors.append(f"{name}: missing from marketplace.json")
    for name in sorted(registered.keys() - on_disk):
        errors.append(f"{name}: in marketplace.json but has no skills/{name}/SKILL.md")
    for name, source in sorted(registered.items()):
        if source != f"./skills/{name}":
            errors.append(f"{name}: marketplace source is {source!r}, expected './skills/{name}'")
    for name in sorted(on_disk - in_readme):
        errors.append(f"{name}: missing from README 'Available skills' table")
    for name in sorted(in_readme - on_disk):
        errors.append(f"{name}: in README but has no skills/{name}/SKILL.md")

    for name in sorted(on_disk):
        evals = ROOT / "skills" / name / "evals" / "evals.json"
        if not evals.exists():
            errors.append(f"{name}: evals/evals.json missing")
            continue
        data = json.loads(evals.read_text())
        if data.get("skill_name") != name or not data.get("evals"):
            errors.append(f"{name}: evals.json needs skill_name == {name!r} and at least one eval")
            continue
        for ev in data["evals"]:
            missing = {"id", "prompt", "expected_output", "expectations"} - ev.keys()
            if missing:
                errors.append(f"{name}: eval {ev.get('id', '?')} missing {sorted(missing)}")

    for e in errors:
        print(f"FAIL: {e}", file=sys.stderr)
    if not errors:
        print(f"OK: {len(on_disk)} skill(s) registered consistently")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
