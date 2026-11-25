import json
from pathlib import Path

p = Path("data/processed/tutor/playbooks/2025_P1_Q1.json")
data = json.loads(p.read_text(encoding="utf-8"))

print("=== 2025 P1 Q1 — question vs assigned skill ===\n")
for sub_id, sub in data.get("subquestions", {}).items():
    q = sub.get("variant_question", "?")[:75]
    skill = sub.get("skill_id", "MISSING")
    print(f"{sub_id}: {q}")
    print(f"         skill={skill}\n")
