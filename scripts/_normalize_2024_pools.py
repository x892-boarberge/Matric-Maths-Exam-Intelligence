"""Normalize 2024 pool schema to match CLI expectations. In-place, no 2025 touched."""
import json
from pathlib import Path

POOL_DIR = Path("data/processed/tutor/variant_pools")
files_2024 = sorted(POOL_DIR.glob("2024_*_pool.json"))

print(f"Normalizing {len(files_2024)} files...\n")

for pool_file in files_2024:
    variants = json.loads(pool_file.read_text(encoding="utf-8-sig"))
    normalized = []
    
    for v in variants:
        # Already normalized? Skip
        if "variant_question" in v:
            normalized.append(v)
            continue
        
        # Build memo_marks from step_scheme
        memo_marks = []
        for step in v.get("step_scheme", []):
            m = step.get("marks", 0)
            desc = step.get("desc", "step")
            memo_marks.append(f"{m} mark(s) for {desc}")
        
        # Fast path / hack / trap / presentation / answer_book_layout
        # Since the generator doesn't produce these, derive simple versions
        steps = v.get("steps", [])
        fast_path = steps[0] if steps else "Follow the standard method carefully."
        answer_book_layout = steps if steps else ["Show your working."]
        presentation = "Write the working clearly. Show all intermediate steps."
        trap = v.get("note", "Check your signs carefully.")
        hack = "Look for the pattern. If stuck, factorise or apply the standard form."
        fatal_error = v.get("note", "Check your working.")
        
        norm = {
            "variant_question": v.get("problem", ""),
            "expected": v.get("expected_answer", ""),
            "demonstration": "\n".join(steps) if steps else "",
            "memo_marks": memo_marks if memo_marks else ["Full marks for correct answer."],
            "fast_path": fast_path,
            "fatal_error": fatal_error,
            "hack": hack,
            "trap": trap,
            "presentation": presentation,
            "answer_book_layout": answer_book_layout,
            "diagram": "not_required",
            "diagram_hint": None,
            "diagram_path": None,
            "diagram_status": "not_required",
        }
        normalized.append(norm)
    
    pool_file.write_text(json.dumps(normalized, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  OK {pool_file.name}: {len(normalized)} variants normalized")

print(f"\nDone. All 2024 pools now match CLI schema.")
