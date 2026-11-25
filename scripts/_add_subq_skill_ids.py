"""Add per-subquestion skill_id to 2024 P1 Q1 — universal fix for tutor focus scope."""
import json
from pathlib import Path

playbook_path = Path("data/processed/tutor/playbooks/2024_P1_Q1.json")
backup = playbook_path.with_suffix(f".json.bak")
backup.write_bytes(playbook_path.read_bytes())
print(f"Backup: {backup}")

data = json.loads(playbook_path.read_text(encoding="utf-8"))

# Map each subquestion to the correct skill from the RULES dict
SKILL_MAP = {
    "1.1.1": "algebra.quadratic.solve",
    "1.1.2": "algebra.quadratic.solve",
    "1.1.3": "algebra.quadratic.inequality",
    "1.1.4": "algebra.exponential.solve",
    "1.1.5": "algebra.surd.solve",
    "1.2":   "algebra.simultaneous.solve",
    "1.3":   "algebra.proof.integer",
}

changed = 0
for sub_id, skill_id in SKILL_MAP.items():
    if sub_id in data.get("subquestions", {}):
        data["subquestions"][sub_id]["skill_id"] = skill_id
        changed += 1
        print(f"  ✓ {sub_id} → {skill_id}")

playbook_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nUpdated {changed}/{len(SKILL_MAP)} subquestions in {playbook_path.name}")

# Verify
print("\n=== Verification ===")
data_after = json.loads(playbook_path.read_text(encoding="utf-8"))
for sub_id, sub in data_after["subquestions"].items():
    print(f"  {sub_id}: {sub.get('skill_id', 'MISSING')}")
