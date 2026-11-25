"""Show available skills and current 2024 P1 Q1 subquestion skill_id assignments."""
import sys, json
sys.path.insert(0, '.')
from pathlib import Path
from src.tutor.diagnosis import RULES

print("=== All skills in RULES ===")
for skill in sorted(RULES.keys()):
    print(f"  {skill}")

print("\n=== 2024 P1 Q1 subquestion skill_ids ===")
data = json.loads(Path("data/processed/tutor/playbooks/2024_P1_Q1.json").read_text(encoding="utf-8"))
print(f"Top-level skill_id: {data.get('skill_id', 'MISSING')}")
for sub_id, sub in data.get("subquestions", {}).items():
    print(f"  {sub_id}: {sub.get('skill_id', 'MISSING (inherits from parent)')}")

print("\n=== 2025 P1 Q1 subquestion skill_ids (for comparison) ===")
data = json.loads(Path("data/processed/tutor/playbooks/2025_P1_Q1.json").read_text(encoding="utf-8"))
print(f"Top-level skill_id: {data.get('skill_id', 'MISSING')}")
for sub_id, sub in data.get("subquestions", {}).items():
    print(f"  {sub_id}: {sub.get('skill_id', 'MISSING (inherits from parent)')}")
