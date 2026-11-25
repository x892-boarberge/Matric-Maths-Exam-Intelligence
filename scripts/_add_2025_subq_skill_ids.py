"""Add per-subquestion skill_id to 2025 P1 Q1."""
import json
from pathlib import Path

playbook_path = Path("data/processed/tutor/playbooks/2025_P1_Q1.json")
if not playbook_path.exists():
    print(f"MISSING: {playbook_path}")
    raise SystemExit(0)

backup = playbook_path.with_suffix(f".json.bak")
backup.write_bytes(playbook_path.read_bytes())

data = json.loads(playbook_path.read_text(encoding="utf-8"))

# 2025 Q1 has 6 subquestions (1.1.1 through 1.2)
SKILL_MAP = {
    "1.1.1": "algebra.quadratic.solve",
    "1.1.2": "algebra.quadratic.solve",
    "1.1.3": "algebra.quadratic.solve",
    "1.1.4": "algebra.quadratic.inequality",  # adjust based on actual 2025 structure
    "1.1.5": "algebra.exponential.solve",
    "1.2":   "algebra.simultaneous.solve",
}

changed = 0
for sub_id, skill_id in SKILL_MAP.items():
    if sub_id in data.get("subquestions", {}):
        data["subquestions"][sub_id]["skill_id"] = skill_id
        changed += 1
        print(f"  ✓ {sub_id} → {skill_id}")

playbook_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nUpdated {changed} subquestions in {playbook_path.name}")

# Verify
print("\n=== Verification ===")
data_after = json.loads(playbook_path.read_text(encoding="utf-8"))
for sub_id, sub in data_after["subquestions"].items():
    print(f"  {sub_id}: {sub.get('skill_id', 'MISSING')}")
