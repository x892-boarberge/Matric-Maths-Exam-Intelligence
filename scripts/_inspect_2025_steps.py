"""Inspect 2025 P1 Q1 step schemes to see what the CSV expects."""
import sys
sys.path.insert(0, '.')
from src.tutor.step_grader import load_steps

steps_map = load_steps()

for qid in ["2025_P1_Q1.1.3", "2025_P1_Q1.1.4", "2025_P1_Q1.1.5"]:
    print("=" * 60)
    print(f"QUESTION: {qid}")
    print("=" * 60)
    steps = steps_map.get(qid, [])
    if not steps:
        print("  (no step scheme found)")
        continue
    for s in steps:
        print(f"  Step {s['index']} [{s['method_group']}]: {s['desc']} ({s['marks']} mark)")
        print(f"    Accepts: {s['forms']}")
        print(f"    Match mode: {s['match_mode']}")
    print()
