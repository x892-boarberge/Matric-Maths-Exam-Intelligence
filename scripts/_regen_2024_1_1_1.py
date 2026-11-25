"""Regenerate 2024_1.1.1_pool.json to match the EXACT examiner fingerprint: x(ax + b) = 0."""
import json, random
from pathlib import Path

OUT_PATH = Path("data/processed/tutor/variant_pools/2024_1.1.1_pool.json")

# The 2024 Q1.1.1 fingerprint: One root is ALWAYS zero, the other is a non-zero integer.
variants = []
random.seed(2024)

for i in range(30):
    # Generate a non-zero integer for the second root (between -9 and 9)
    root = random.choice([n for n in range(-9, 10) if n != 0])
    
    # 50% chance of a leading coefficient > 1 (e.g., 3x(x+4)=0)
    a = random.choice([1, 1, 1, 2, 3, 4]) 
    
    if a == 1:
        problem = f"Solve for x: x(x {root:+d}) = 0"
        steps = [
            f"x = 0 or x {root:+d} = 0",
            f"x = 0 or x = {-root}",
            "Answer: x = 0 or x = " + str(-root)
        ]
        expected = f"x = 0 or x = {-root}"
    else:
        problem = f"Solve for x: {a}x(x {root:+d}) = 0"
        steps = [
            f"x = 0 or {a}x {root:+d} = 0",
            f"x = 0 or {a}x = {-root}",
            f"x = 0 or x = {-root}/{a}",
            f"Answer: x = 0 or x = {-root}/{a}"
        ]
        expected = f"x = 0 or x = {-root}/{a}"

    variant = {
        "variant_question": problem,
        "expected": expected,
        "demonstration": "\n".join(steps),
        "memo_marks": [
            "1 mark for x = 0",
            f"1 mark for x = {-root}" if a == 1 else f"1 mark for x = {-root}/{a}"
        ],
        "fast_path": "A product equals zero means at least one factor is zero. Set each factor to 0.",
        "fatal_error": "DBE says: Many candidates divide by x and lose the x = 0 solution.",
        "hack": "Two brackets multiply to zero means one of them is zero. Don't divide by x!",
        "trap": "Do not divide by x. You will lose the x = 0 solution.",
        "presentation": "Write 'x = 0 or x = ...' clearly.",
        "answer_book_layout": steps,
        "diagram": "not_required",
        "diagram_hint": None,
        "diagram_path": None,
        "diagram_status": "not_required"
    }
    variants.append(variant)

OUT_PATH.write_text(json.dumps(variants, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"✓ Overwrote {OUT_PATH.name} with 30 fingerprint-perfect variants.")
print(f"  Sample 1: {variants[0]['variant_question']}")
print(f"  Sample 2: {variants[1]['variant_question']}")
print(f"  Sample 3: {variants[2]['variant_question']}")
