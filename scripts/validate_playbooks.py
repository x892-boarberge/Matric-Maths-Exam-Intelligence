"""Validate every playbook has per-subquestion skill_id. Fails loudly if any missing."""
import json
import sys
from pathlib import Path

PLAYBOOK_DIR = Path("data/processed/tutor/playbooks")
REQUIRED_FIELDS = ["skill_id", "variant_question", "expected", "demonstration"]

violations = []
playbooks_checked = 0
subquestions_checked = 0

for playbook_file in sorted(PLAYBOOK_DIR.glob("*.json")):
    try:
        data = json.loads(playbook_file.read_text(encoding="utf-8"))
    except Exception as e:
        violations.append((playbook_file.name, "FILE", f"Cannot parse: {e}"))
        continue
    
    playbooks_checked += 1
    subs = data.get("subquestions", {})
    for sub_id, sub in subs.items():
        subquestions_checked += 1
        for field in REQUIRED_FIELDS:
            if not sub.get(field):
                violations.append((playbook_file.name, sub_id, f"missing '{field}'"))

print("=" * 60)
print("PLAYBOOK VALIDATION")
print("=" * 60)
print(f"Playbooks checked:    {playbooks_checked}")
print(f"Subquestions checked: {subquestions_checked}")
print(f"Violations:           {len(violations)}")
print()

if violations:
    print("VIOLATIONS:")
    for fname, sub, msg in violations:
        print(f"  {fname} [{sub}]: {msg}")
    print()
    print("FAIL — fix these before using the playbooks.")
    sys.exit(1)
else:
    print("PASS — all playbooks are complete.")
    sys.exit(0)
