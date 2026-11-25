"""Fix 2025 Q1 mappings, heal missing 'expected', verify 2024 Q1.1.2."""
import json
from pathlib import Path

# =========================================================
# FIX 1: Correct 2025 P1 Q1 skill mappings & expected fields
# =========================================================
p25 = Path("data/processed/tutor/playbooks/2025_P1_Q1.json")
data25 = json.loads(p25.read_text(encoding="utf-8"))

# Correct mapping based on the actual question text
correct_2025_skills = {
    "1.1.1": "algebra.quadratic.solve",
    "1.1.2": "algebra.quadratic.solve",
    "1.1.3": "algebra.quadratic.inequality",   # x^2 - 4x > 0
    "1.1.4": "algebra.exponential.solve",      # 3^(2x) - 10(3^x) + 9 = 0
    "1.1.5": "algebra.surd.solve",             # √(1/√x + 3) = 1/√x
    "1.2":   "algebra.simultaneous.solve"
}

for sub_id, skill_id in correct_2025_skills.items():
    if sub_id in data25.get("subquestions", {}):
        sub = data25["subquestions"][sub_id]
        sub["skill_id"] = skill_id
        # Heal missing 'expected'
        if "expected" not in sub:
            sub["expected"] = sub.get("expected_answer", sub.get("answer", ""))

p25.write_text(json.dumps(data25, indent=2, ensure_ascii=False), encoding="utf-8")
print("✓ Fixed 2025 Q1 skill mappings and healed 'expected' fields.")

# =========================================================
# FIX 2: Ensure 2024 Q1.1.2 has 'expected' field
# =========================================================
p24 = Path("data/processed/tutor/playbooks/2024_P1_Q1.json")
data24 = json.loads(p24.read_text(encoding="utf-8"))

healed_2024 = 0
for sub_id, sub in data24.get("subquestions", {}).items():
    if "expected" not in sub:
        # If it's missing, we know the answers for Q1 from the memo
        expected_answers = {
            "1.1.1": "x = 0 or x = 3",
            "1.1.2": "x = 1.71 or x = 0.29",
            "1.1.3": "x < -1 or x > 3",
            "1.1.4": "x = 3",
            "1.1.5": "x = 0",
            "1.2": "x = 3.5, y = -4 or x = 1, y = 1",
            "1.3": "n is an odd integer, n >= 3"
        }
        if sub_id in expected_answers:
            sub["expected"] = expected_answers[sub_id]
            healed_2024 += 1

p24.write_text(json.dumps(data24, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"✓ Healed {healed_2024} missing 'expected' fields in 2024 Q1.")

print("\nRun `py scripts\\validate_playbooks.py` to verify Q1s are clean.")
