"""Professional QA Test Harness for MethodMarker Q1 (2024 & 2025)."""
import sys, json
sys.path.insert(0, '.')
from pathlib import Path
from src.tutor.step_grader import grade_steps
from src.tutor.diagnosis import diagnose
from src.tutor.question_loader import load_year_questions

def run_qa():
    print("=" * 70)
    print("  PROFESSIONAL QA TEST HARNESS — Q1 (2024 & 2025)")
    print("=" * 70)

    # 1. Test Text Overrides
    print("\n[TEST 1] Checking Prompt Overrides...")
    missing_text = 0
    for yr in ["2024", "2025"]:
        qs = load_year_questions(yr, "1")
        for q in qs:
            if "1." in q.problem_id:
                prompt = getattr(q, "prompt", "")
                if "isthe" in prompt or "e x" in prompt or "Fiv" in prompt or not prompt:
                    print(f"  [FAIL] {q.problem_id}: Text is still broken -> {prompt}")
                    missing_text += 1
                else:
                    print(f"  [PASS] {q.problem_id}: {prompt[:50]}...")
    if missing_text == 0:
        print("  ✅ ALL TEXT OVERRIDES PERFECT.")

    # 2. Test Variant Pools
    print("\n[TEST 2] Checking Variant Pools...")
    for yr in ["2024", "2025"]:
        for sub in ["1.1.1", "1.1.2", "1.1.3", "1.1.4", "1.1.5", "1.2", "1.3"]:
            pool = Path(f"data/processed/tutor/variant_pools/{yr}_{sub}_pool.json")
            if not pool.exists():
                print(f"  [FAIL] {yr} Q{sub}: Pool MISSING")
            elif len(json.loads(pool.read_text(encoding="utf-8"))) == 0:
                print(f"  [FAIL] {yr} Q{sub}: Pool is EMPTY")
            else:
                print(f"  [PASS] {yr} Q{sub}: Pool OK")

    # 3. Test Step Grader & Diagnosis on 2024 Q1
    print("\n[TEST 3] Simulating 2024 Q1 Correct Answers...")
    tests_2024 = [
        ("1.1.1", ["x = 0 or x = 3"], 2),
        ("1.1.2", ["2x^2 - 4x + 1 = 0", "x = (4 ± sqrt(16 - 8)) / 4", "x = 1.71 or x = 0.29"], 4),
        ("1.1.3", ["(x - 3)(x + 1) > 0", "CV: x = 3 or x = -1", "x < -1 or x > 3"], 4),
        ("1.1.4", ["2^(2x) - 4(2^x) - 32 = 0", "Let k = 2^x", "k^2 - 4k - 32 = 0", "(k - 8)(k + 4) = 0", "2^x = 8 or 2^x = -4", "reject 2^x = -4", "x = 3"], 5),
        ("1.1.5", ["sqrt(-2x + 4) = x + 2", "-2x + 4 = (x + 2)^2", "-2x + 4 = x^2 + 4x + 4", "x^2 + 6x = 0", "x(x + 6) = 0", "x = 0 or x = -6", "reject x = -6", "x = 0"], 4),
        ("1.2", ["y = 3 - 2x", "(3 - 2x)^2 + x(3 - 2x) = 2", "9 - 12x + 4x^2 + 3x - 2x^2 = 2", "2x^2 - 9x + 7 = 0", "(2x - 7)(x - 1) = 0", "x = 7/2 or x = 1", "y = -4 or y = 1"], 5)
    ]
    for sub, lines, expected_marks in tests_2024:
        res = grade_steps(f"2024_P1_Q1.{sub}", lines)
        awarded = res.get("awarded_marks", 0)
        if awarded == expected_marks:
            print(f"  [PASS] 2024 Q{sub}: {awarded}/{expected_marks} marks")
        else:
            print(f"  [FAIL] 2024 Q{sub}: Got {awarded}/{expected_marks} marks. Missing: {[s['desc'] for s in res.get('steps',[]) if s['match_status']=='NOT_MATCHED']}")

    # 4. Test Step Grader & Diagnosis on 2025 Q1
    print("\n[TEST 4] Simulating 2025 Q1 Correct Answers...")
    tests_2025 = [
        ("1.1.1", ["x = -5 or x = 2"], 2),
        ("1.1.2", ["5x^2 + 9x + 2 = 0", "x = (-9 ± sqrt(81 - 40)) / 10", "x = (-9 ± sqrt(41)) / 10", "x = -0.26 or x = -1.54"], 4),
        ("1.1.3", ["8x^2 - 2x > 0", "2x(4x - 1) > 0", "CV: x = 0 or x = 1/4", "x < 0 or x > 1/4"], 4),
        ("1.1.4", ["2(2^x)^2 - 9(2^x) + 4 = 0", "Let k = 2^x", "2k^2 - 9k + 4 = 0", "(2k - 1)(k - 4) = 0", "k = 1/2 or k = 4", "2^x = 1/2 or 2^x = 4", "x = -1 or x = 2"], 4),
        ("1.1.5", ["Let k = 1/sqrt(x)", "sqrt(k + 2) = k", "k + 2 = k^2", "k^2 - k - 2 = 0", "(k - 2)(k + 1) = 0", "k = 2 or k = -1", "reject k = -1", "1/sqrt(x) = 2", "x = 1/4"], 5)
    ]
    for sub, lines, expected_marks in tests_2025:
        res = grade_steps(f"2025_P1_Q1.{sub}", lines)
        awarded = res.get("awarded_marks", 0)
        if awarded == expected_marks:
            print(f"  [PASS] 2025 Q{sub}: {awarded}/{expected_marks} marks")
        else:
            print(f"  [FAIL] 2025 Q{sub}: Got {awarded}/{expected_marks} marks. Missing: {[s['desc'] for s in res.get('steps',[]) if s['match_status']=='NOT_MATCHED']}")

    # 5. Test DBE Traps (Diagnosis)
    print("\n[TEST 5] Simulating DBE Traps (Diagnosis)...")
    traps = [
        ("2024_P1_Q1.1.1", "x = 3", "M_INCOMPLETE_ROOTS"),
        ("2024_P1_Q1.1.2", "x = 1.71", "M_INSUFFICIENT_WORKING"),
        ("2024_P1_Q1.1.3", "-1 < x < 3", "M_INEQ_TREATED_AS_EQUATION"),
        ("2024_P1_Q1.1.4", "2^x - 2^x + 2 - 32 = 0", "M_EXP_LAW_MISAPPLIED"),
        ("2024_P1_Q1.1.5", "x = -6", "M_EXTRANEOUS_ROOT_NOT_REJECTED"),
    ]
    for pid, wrong_text, expected_mid in traps:
        skill = pid.split(".")[0] + "." + pid.split(".")[1] + ".solve"
        diag = diagnose(skill, wrong_text, "")
        if diag.misconception_id == expected_mid:
            print(f"  [PASS] {pid}: Correctly diagnosed {expected_mid}")
        else:
            print(f"  [FAIL] {pid}: Expected {expected_mid}, got {diag.misconception_id}")

    print("\n" + "=" * 70)

if __name__ == "__main__":
    run_qa()
