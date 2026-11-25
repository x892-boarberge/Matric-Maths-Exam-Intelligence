"""Fix: add 2024 prompt overrides + harden focus filter."""
import sys, datetime
from pathlib import Path

# =========================================================
# FIX 1: Add 2024 overrides (correct format from actual file)
# =========================================================
ql = Path("src/tutor/question_loader.py")
backup = ql.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(ql.read_bytes())
print(f"Backup: {backup}")

src = ql.read_text(encoding="utf-8")

# Exact anchor from the file (matching the 4.6 line + closing brace)
old_block = '''    ("2025", "1", "4", "4.6"): "h is obtained when f^-1 is translated 5 units to the right. Determine the y-values of h where x > 4.",
}'''

new_block = '''    ("2025", "1", "4", "4.6"): "h is obtained when f^-1 is translated 5 units to the right. Determine the y-values of h where x > 4.",
    ("2024", "1", "1", "1.1.1"): "Solve for x: x(x - 3) = 0",
    ("2024", "1", "1", "1.1.2"): "Solve for x: 2x^2 + 1 = 4x (correct to TWO decimal places)",
    ("2024", "1", "1", "1.1.3"): "Solve for x: x^2 - 2x - 3 > 0",
    ("2024", "1", "1", "1.1.4"): "Solve for x: 2^(2x) - 2^(x+2) - 32 = 0",
    ("2024", "1", "1", "1.1.5"): "Solve for x: sqrt(-2x + 4) - x = 2",
    ("2024", "1", "1", "1.2"): "Solve for x and y simultaneously: 2x + y = 3 and y^2 + xy = 2",
    ("2024", "1", "1", "1.3"): "Consider the product (1 + 1/2)(1 + 1/3)(1 + 1/4)... Determine all values of n for which the product is an integer.",
}'''

if old_block not in src:
    print("FATAL: PROMPT_OVERRIDES anchor still not found")
    print("Look for the exact closing line and paste it")
    sys.exit(1)

src = src.replace(old_block, new_block, 1)
ql.write_text(src, encoding="utf-8")
print("✓ Fix 1: 7 x 2024 Q1 overrides added to PROMPT_OVERRIDES")


# =========================================================
# FIX 2: Replace the fallback focus filter with a robust one
# that reads from the curated playbook (not OCR-polluted prompt)
# =========================================================
cli = Path("scripts/cli_tutor.py")
backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(cli.read_bytes())
print(f"Backup: {backup}")

src = cli.read_text(encoding="utf-8")

# Find whatever focus block exists now (fallback version from last patch)
old_focus = '''                _drill = get_drill_for_skill(learner_id, subq.skill_id)
                if _drill:
                    # FORCE FILTER: Don't show bracket focus on non-bracket questions
                    if _drill.get("misconception_id") == "M_SIGN_ERROR_READING_ROOT":
                        _prompt_text = getattr(subq, "prompt", "")
                        if "(" not in _prompt_text and ")" not in _prompt_text:
                            _drill = None
                if _drill:'''

new_focus = '''                _drill = get_drill_for_skill(learner_id, subq.skill_id)
                if _drill:
                    # ROBUST FILTER: check curated playbook variant_question
                    # (not OCR-polluted prompt, which may contain stray brackets)
                    if _drill.get("misconception_id") == "M_SIGN_ERROR_READING_ROOT":
                        _clean_text = ""
                        try:
                            import json as _jf
                            from pathlib import Path as _pf
                            _pid = subq.problem_id  # e.g., 2024_P1_Q1.1.1
                            _parts = _pid.split("_")
                            _yr = _parts[0]
                            _q_part = _parts[-1] if len(_parts) >= 1 else ""
                            _paper = _parts[1].replace("P","") if len(_parts) > 1 else "1"
                            # q_num from "1.1.1" -> "1"
                            _qnum = _q_part.split(".")[0] if "." in _q_part else _q_part
                            _sub_key = _q_part  # "1.1.1"
                            _pb_path = _pf(f"data/processed/tutor/playbooks/{_yr}_P{_paper}_Q{_qnum}.json")
                            if _pb_path.exists():
                                _pb = _jf.loads(_pb_path.read_text(encoding="utf-8"))
                                _sd = _pb.get("subquestions", {}).get(_sub_key, {})
                                _clean_text = _sd.get("paper_reads") or _sd.get("variant_question") or ""
                        except Exception:
                            _clean_text = ""
                        if "(" not in _clean_text and ")" not in _clean_text:
                            _drill = None
                if _drill:'''

if old_focus not in src:
    print("WARN: focus filter anchor not found — attempting original form")
    # Original form before any focus patch
    old_focus = '''                _drill = get_drill_for_skill(learner_id, subq.skill_id)
                if _drill:'''
    new_focus = '''                _drill = get_drill_for_skill(learner_id, subq.skill_id)
                if _drill:
                    # ROBUST FILTER: check curated playbook variant_question
                    if _drill.get("misconception_id") == "M_SIGN_ERROR_READING_ROOT":
                        _clean_text = ""
                        try:
                            import json as _jf
                            from pathlib import Path as _pf
                            _pid = subq.problem_id
                            _parts = _pid.split("_")
                            _yr = _parts[0]
                            _q_part = _parts[-1] if len(_parts) >= 1 else ""
                            _paper = _parts[1].replace("P","") if len(_parts) > 1 else "1"
                            _qnum = _q_part.split(".")[0] if "." in _q_part else _q_part
                            _sub_key = _q_part
                            _pb_path = _pf(f"data/processed/tutor/playbooks/{_yr}_P{_paper}_Q{_qnum}.json")
                            if _pb_path.exists():
                                _pb = _jf.loads(_pb_path.read_text(encoding="utf-8"))
                                _sd = _pb.get("subquestions", {}).get(_sub_key, {})
                                _clean_text = _sd.get("paper_reads") or _sd.get("variant_question") or ""
                        except Exception:
                            _clean_text = ""
                        if "(" not in _clean_text and ")" not in _clean_text:
                            _drill = None
                if _drill:'''

if old_focus not in src:
    print("FATAL: no focus filter anchor found at all")
    sys.exit(1)

src = src.replace(old_focus, new_focus, 1)
cli.write_text(src, encoding="utf-8")
print("✓ Fix 2: Focus filter now reads curated playbook variant_question")
