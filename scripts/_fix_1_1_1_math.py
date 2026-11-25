"""Regenerate 2024_1.1.1_pool with CORRECT math: ax(x+b)=0 has roots x=0 and x=-b."""
import json, random
from pathlib import Path

OUT_PATH = Path("data/processed/tutor/variant_pools/2024_1.1.1_pool.json")
random.seed(2024)

variants = []
for i in range(30):
    root = random.choice([n for n in range(-9, 10) if n != 0])
    a = random.choice([1, 1, 1, 2, 3, 4])

    if a == 1:
        problem = f"Solve for x: x(x {root:+d}) = 0"
        expected = f"x = 0 or x = {-root}"
    else:
        problem = f"Solve for x: {a}x(x {root:+d}) = 0"
        expected = f"x = 0 or x = {-root}"  # CORRECTED: ax(x+b)=0 has roots x=0 and x=-b

    demo_steps = [
        "The Zero Product Property states that if A * B = 0, then A = 0 or B = 0.",
        f"Here, A = {a}x and B = (x {root:+d}).",
        f"Therefore, {a}x = 0 or x {root:+d} = 0.",
        "From the first factor (the coefficient with x): x = 0.",
        f"From the second factor: x {root:+d} = 0, so x = {-root}.",
        "Do NOT divide by x. You will lose the x = 0 root.",
        f"Final answer: {expected}"
    ]

    variant = {
        "variant_question": problem,
        "expected": expected,
        "demonstration": "\n".join(demo_steps),
        "memo_marks": ["1 mark for x = 0", f"1 mark for x = {-root}"],
        "fast_path": "A product equals zero means at least one factor is zero. Set each factor to 0, including the x.",
        "fatal_error": "DBE says: Many candidates divide by x and lose the x = 0 solution.",
        "hack": "Two brackets multiply to zero means one of them is zero. Don't divide by x!",
        "trap": "Do not divide by x. You will lose the x = 0 solution.",
        "presentation": "Write 'x = 0 or x = ...' clearly.",
        "answer_book_layout": demo_steps,
        "diagram": "not_required",
        "diagram_hint": None,
        "diagram_path": None,
        "diagram_status": "not_required",
    }
    variants.append(variant)

OUT_PATH.write_text(json.dumps(variants, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"✓ Regenerated 30 variants with correct math")
print(f"  Sample: {variants[0]['variant_question']}")
print(f"  Expected: {variants[0]['expected']}")
print(f"  Demo (line 6): {variants[0]['demonstration'].split(chr(10))[5]}")
