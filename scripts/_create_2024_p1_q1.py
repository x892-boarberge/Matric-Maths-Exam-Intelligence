"""Create 2024 P1 Q1 playbook."""
import json
from pathlib import Path

playbook = {
    "question_id": "2024_P1_Q1",
    "foundation_text": "Algebra: solving quadratics, inequalities, exponential equations, surds, simultaneous equations, and number patterns.",
    "acronym_strip": "Quadratic: factorise first, then formula. Inequality: solve as equation, test intervals. Exponential: substitute k = a^x. Surd: isolate, square, check validity.",
    "subquestions": {
        "1.1.1": {
            "variant_question": "Solve for x: x(x - 3) = 0",
            "expected": "x = 0 or x = 3",
            "demonstration": "1. x = 0 or x - 3 = 0.\n2. x = 0 or x = 3.",
            "memo_marks": ["1 mark for x = 0", "1 mark for x = 3"],
            "fast_path": "If a product equals zero, at least one factor must be zero. Set each factor to 0 and solve.",
            "fatal_error": "DBE says: Many candidates wrote only one answer. A quadratic equation almost always has two roots.",
            "hack": "Two brackets multiply to zero means one of them is zero.",
            "trap": "Do not divide by x. You will lose the x = 0 solution.",
            "presentation": "Write 'x = 0 or x = 3' clearly.",
            "answer_book_layout": ["x(x - 3) = 0", "x = 0 or x - 3 = 0", "x = 0 or x = 3"]
        },
        "1.1.2": {
            "variant_question": "Solve for x: 2x^2 + 1 = 4x (correct to TWO decimal places)",
            "expected": "x = 1.71 or x = 0.29",
            "demonstration": "1. 2x^2 - 4x + 1 = 0 (standard form).\n2. x = [-(-4) +/- sqrt((-4)^2 - 4(2)(1))] / (2*2).\n3. x = (4 +/- sqrt(8)) / 4.\n4. x = (4 +/- 2*sqrt(2)) / 4 = 1 +/- sqrt(2)/2.\n5. x = 1 + 0.707... or x = 1 - 0.707...\n6. x = 1.71 or x = 0.29.",
            "memo_marks": ["1 mark for standard form", "1 mark for substitution into formula", "1 mark for simplification", "1 mark for both answers correct to 2 dec places"],
            "fast_path": "Move everything to one side, then use the quadratic formula.",
            "fatal_error": "DBE says: Candidates did not write the equation correctly in standard form, so they substituted incorrectly.",
            "hack": "Standard form means ax^2 + bx + c = 0. No exceptions.",
            "trap": "Do not round off too early. Keep the surd form until the very last step.",
            "presentation": "Show the formula substitution. Do not skip steps.",
            "answer_book_layout": ["2x^2 - 4x + 1 = 0", "x = (4 +/- sqrt(8)) / 4", "x = 1.71 or x = 0.29"]
        },
        "1.1.3": {
            "variant_question": "Solve for x: x^2 - 2x - 3 > 0",
            "expected": "x < -1 or x > 3",
            "demonstration": "1. x^2 - 2x - 3 = 0 (find critical points).\n2. (x - 3)(x + 1) = 0.\n3. x = 3 or x = -1.\n4. Test intervals: x < -1 (positive), -1 < x < 3 (negative), x > 3 (positive).\n5. Since we want > 0, the solution is x < -1 or x > 3.",
            "memo_marks": ["1 mark for critical values", "1 mark for correct intervals", "1 mark for correct inequality signs", "1 mark for final answer"],
            "fast_path": "Solve as an equation, draw a quick parabola sketch, and read off where it is above the x-axis.",
            "fatal_error": "DBE says: Many candidates treated the inequality as an equation and then struggled to interpret the answer to the question.",
            "hack": "A smiley face parabola. It is positive outside the roots, negative inside.",
            "trap": "Do not write -1 < x < 3. That is where the parabola is negative.",
            "presentation": "Write as an inequality, not an interval.",
            "answer_book_layout": ["(x - 3)(x + 1) = 0", "Critical values: x = 3 or x = -1", "x < -1 or x > 3"]
        },
        "1.1.4": {
            "variant_question": "Solve for x: 2^(2x) - 2^(x+2) - 32 = 0",
            "expected": "x = 3",
            "demonstration": "1. 2^(2x) = (2^x)^2.\n2. 2^(x+2) = 4 * 2^x.\n3. Let k = 2^x. Then k^2 - 4k - 32 = 0.\n4. (k - 8)(k + 4) = 0.\n5. k = 8 or k = -4.\n6. 2^x = 8 => x = 3.\n7. 2^x = -4 has no real solution.\n8. x = 3.",
            "memo_marks": ["1 mark for substitution k = 2^x", "1 mark for standard form k^2 - 4k - 32 = 0", "1 mark for factorising", "1 mark for rejecting k = -4", "1 mark for x = 3"],
            "fast_path": "Recognise the hidden quadratic. Substitute k = 2^x.",
            "fatal_error": "DBE says: Many candidates applied exponential laws incorrectly, arriving at 2^(2x) - 2^x + 2 - 25 = 0. Also: Many candidates did not check the validity of their solutions.",
            "hack": "If the exponents are multiples of each other, it is a hidden quadratic.",
            "trap": "Do not forget to reject the negative root. 2^x cannot be negative.",
            "presentation": "Show the substitution clearly.",
            "answer_book_layout": ["Let k = 2^x", "k^2 - 4k - 32 = 0", "(k - 8)(k + 4) = 0", "k = 8 or k = -4 (reject)", "x = 3"]
        },
        "1.1.5": {
            "variant_question": "Solve for x: sqrt(-2x + 4) - x = 2",
            "expected": "x = 0",
            "demonstration": "1. sqrt(-2x + 4) = x + 2.\n2. Square both sides: -2x + 4 = x^2 + 4x + 4.\n3. x^2 + 6x = 0.\n4. x(x + 6) = 0.\n5. x = 0 or x = -6.\n6. Check x = 0: sqrt(4) - 0 = 2 (valid).\n7. Check x = -6: sqrt(16) - (-6) = 4 + 6 = 10 != 2 (invalid).\n8. x = 0.",
            "memo_marks": ["1 mark for isolating the surd", "1 mark for squaring both sides", "1 mark for finding both roots", "1 mark for rejecting x = -6"],
            "fast_path": "Isolate the surd, square, solve, check every root.",
            "fatal_error": "DBE says: Candidates did not check the validity of their solutions.",
            "hack": "If a root makes the LHS negative, reject it.",
            "trap": "Do not skip the validity check. That is where the marks are.",
            "presentation": "Show the check clearly.",
            "answer_book_layout": ["sqrt(-2x + 4) = x + 2", "-2x + 4 = x^2 + 4x + 4", "x^2 + 6x = 0", "x(x + 6) = 0", "x = 0 or x = -6", "Check: x = -6 invalid", "x = 0"]
        },
        "1.2": {
            "variant_question": "Solve for x and y simultaneously: 2x + y = 3 and y^2 + xy = 2",
            "expected": "x = 1, y = 1 or x = 3.5, y = -4",
            "demonstration": "1. From 2x + y = 3: y = 3 - 2x.\n2. Substitute into y^2 + xy = 2: (3 - 2x)^2 + x(3 - 2x) = 2.\n3. 9 - 12x + 4x^2 + 3x - 2x^2 = 2.\n4. 2x^2 - 9x + 7 = 0.\n5. (2x - 7)(x - 1) = 0.\n6. x = 3.5 or x = 1.\n7. If x = 3.5: y = 3 - 7 = -4.\n8. If x = 1: y = 3 - 2 = 1.",
            "memo_marks": ["1 mark for substitution", "1 mark for standard form", "1 mark for factorising", "1 mark for x values", "1 mark for y values"],
            "fast_path": "Isolate y from the linear equation, substitute into the quadratic, solve.",
            "fatal_error": "DBE says: Candidates found the x values but not the y values. A simultaneous equation answer needs both.",
            "hack": "The linear equation is your friend. Always isolate one variable.",
            "trap": "Do not forget to substitute back to find y.",
            "presentation": "Write the final answer as coordinate pairs.",
            "answer_book_layout": ["y = 3 - 2x", "2x^2 - 9x + 7 = 0", "(2x - 7)(x - 1) = 0", "x = 3.5 or x = 1", "x = 3.5 => y = -4", "x = 1 => y = 1", "(3.5; -4) and (1; 1)"]
        },
        "1.3": {
            "variant_question": "Consider the product (1 + 1/2)(1 + 1/3)(1 + 1/4)... Each factor is of the form (1 + 1/n) for n >= 2. Determine ALL values of n for which the product will be an integer.",
            "expected": "n is an odd integer, n >= 3",
            "demonstration": "1. Simplify the product: (3/2)(4/3)(5/4)...((n+1)/n).\n2. This is a telescoping product. Cancel adjacent terms: the product is (n+1)/2.\n3. For (n+1)/2 to be an integer, n+1 must be even.\n4. Therefore n must be odd.\n5. Since n >= 2, the values of n are all odd integers >= 3.",
            "memo_marks": ["1 mark for simplifying the product to (n+1)/2", "1 mark for stating n+1 must be even", "1 mark for concluding n is odd and n >= 3"],
            "fast_path": "Write out the first few fractions and notice the cancellation. The product collapses to (n+1)/2.",
            "fatal_error": "DBE says: Most candidates were unable to establish the pattern generated in Q1.3.",
            "hack": "Write the fractions out explicitly: (3/2) * (4/3) * (5/4)... The middle terms cancel.",
            "trap": "Do not forget that n >= 2. So n = 1 is excluded.",
            "presentation": "Write the general product first, then cancel, then solve the inequality.",
            "answer_book_layout": ["(3/2)(4/3)(5/4)...((n+1)/n)", "= (n+1)/2", "n+1 must be even", "n is odd, n >= 3"]
        }
    }
}

# Ensure dir exists
out_dir = Path("data/processed/tutor/playbooks")
out_dir.mkdir(parents=True, exist_ok=True)

out_path = out_dir / "2024_P1_Q1.json"
out_path.write_text(json.dumps(playbook, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"✓ Playbook saved: {out_path}")
print(f"  Subquestions: {len(playbook['subquestions'])}")
print(f"  Size: {out_path.stat().st_size} bytes")
