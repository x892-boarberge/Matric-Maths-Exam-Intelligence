"""Show where subq.skill_id comes from for 2024 P1 Q1."""
import sys
sys.path.insert(0, '.')

# Try the loader the CLI uses
try:
    from src.tutor.question_loader import subquestion_info, load_question
    print("=== subquestion_info for 2024 P1 Q1 subquestions ===")
    for sub in ["1.1.1", "1.1.2", "1.1.3", "1.1.4", "1.1.5", "1.2", "1.3"]:
        try:
            info = subquestion_info(f"2024_P1_Q1.{sub}")
            if info:
                print(f"  {sub}: skill_id = {info.get('skill_id', '?')}")
            else:
                print(f"  {sub}: (no info)")
        except Exception as e:
            print(f"  {sub}: ERROR {type(e).__name__}: {e}")
except ImportError as e:
    print(f"Cannot import question_loader: {e}")

# Also try loading the question
print("\n=== load_question for 2024_P1_Q1 ===")
try:
    from src.tutor.question_loader import load_question
    q = load_question("2024_P1_Q1")
    if q:
        for subq in q.get("subquestions", []):
            print(f"  {subq.get('problem_id', '?')}: skill_id = {subq.get('skill_id', '?')}")
except Exception as e:
    print(f"ERROR: {type(e).__name__}: {e}")

# Try to see the mapping file if it exists
from pathlib import Path
print("\n=== Possible mapping files ===")
for p in [
    "data/processed/tutor/subquestion_skills.json",
    "data/processed/tutor/skill_map.json",
    "data/processed/tutor/subquestion_map.json",
]:
    path = Path(p)
    if path.exists():
        print(f"  EXISTS: {p}")
    else:
        print(f"  missing: {p}")
