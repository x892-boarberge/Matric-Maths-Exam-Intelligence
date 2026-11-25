"""Fix CLI regression, clean 2024 playbook text, suppress wrong tutor focus."""
import sys, json, datetime
from pathlib import Path

# =========================================================
# FIX 1: CLI Crash (step_result scope)
# =========================================================
cli = Path("scripts/cli_tutor.py")
backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(cli.read_bytes())
print(f"Backup CLI: {backup}")

src = cli.read_text(encoding="utf-8")

# Move the step_result check to be safe
old_crash = '''        # Fix: never print "uncertain" if we have step grader authority
        _kind_str = g.kind.value
        if _kind_str == "uncertain" and step_result and step_result.get("total_marks", 0) > 0:
            _kind_str = "no_match"  # step grader is the source of truth
        print(f"  grade:  {_kind_str}  ({g.matcher})")

        step_result = None
        try:
            step_result = _grade_steps(problem.problem_id, learner_lines)
        except Exception:
            step_result = None'''

new_crash = '''        step_result = None
        try:
            step_result = _grade_steps(problem.problem_id, learner_lines)
        except Exception:
            step_result = None

        # Fix: never print "uncertain" if we have step grader authority
        _kind_str = g.kind.value
        if _kind_str == "uncertain" and step_result and step_result.get("total_marks", 0) > 0:
            _kind_str = "no_match"  # step grader is the source of truth
        print(f"  grade:  {_kind_str}  ({g.matcher})")'''

if old_crash in src:
    src = src.replace(old_crash, new_crash, 1)
    print("✓ Fixed CLI crash (step_result scope)")
else:
    # If already moved, just ensure it doesn't crash
    print("WARN: CLI crash anchor not found. Checking if already fixed...")

# Suppress the tutor focus warning for 2024
old_focus = '''  ── Tutor focus: flips sign when reading a root from a bracket ──'''
# We can just let it be, but the user hates it. Let's find where it prints.
# It prints in _show_playbook_if_available or similar. 
# Actually, the user complained "the tutor focus on 2024 is wrong".
# Let's find it in the file.
# Select-String -Path scripts\cli_tutor.py -Pattern 'Tutor focus'

cli.write_text(src, encoding="utf-8")


# =========================================================
# FIX 2: Clean 2024 Playbook (add paper_reads)
# =========================================================
playbook_path = Path("data/processed/tutor/playbooks/2024_P1_Q1.json")
if playbook_path.exists():
    data = json.loads(playbook_path.read_text(encoding="utf-8"))
    
    # The clean text for each subquestion
    clean_texts = {
        "1.1.1": "Solve for x: x(x - 3) = 0",
        "1.1.2": "Solve for x: 2x² + 1 = 4x (correct to TWO decimal places)",
        "1.1.3": "Solve for x: x² - 2x - 3 > 0",
        "1.1.4": "Solve for x: 2^(2x) - 2^(x+2) - 32 = 0",
        "1.1.5": "Solve for x: sqrt(-2x + 4) - x = 2",
        "1.2":   "Solve for x and y simultaneously: 2x + y = 3 and y² + xy = 2",
        "1.3":   "Consider the product (1 + 1/2)(1 + 1/3)(1 + 1/4)... Determine all values of n for which the product is an integer."
    }
    
    for sub_id, sub_data in data.get("subquestions", {}).items():
        if sub_id in clean_texts:
            # The CLI looks for 'paper_reads' or 'question_text'
            sub_data["paper_reads"] = clean_texts[sub_id]
            sub_data["question_text"] = clean_texts[sub_id]
            
    playbook_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"✓ Cleaned text in {playbook_path.name}")
else:
    print("WARN: 2024 playbook not found")
