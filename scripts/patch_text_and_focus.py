"""Fix: prompt overrides for 2024, and force tutor focus filter."""
import sys, datetime
from pathlib import Path

# =========================================================
# FIX 1: Add 2024 prompts to question_loader.py overrides
# =========================================================
ql = Path("src/tutor/question_loader.py")
backup = ql.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
backup.write_bytes(ql.read_bytes())
print(f"Backup: {backup}")

src = ql.read_text(encoding="utf-8")

# Find the PROMPT_OVERRIDES dictionary and inject 2024 Q1
old_overrides = '''PROMPT_OVERRIDES = {
    ('2025', '1', '4', '4.1'): 'Calculate the value of t. Point (3; t) lies on f(x) = log_{1/3}(x).','''

new_overrides = '''PROMPT_OVERRIDES = {
    ('2025', '1', '4', '4.1'): 'Calculate the value of t. Point (3; t) lies on f(x) = log_{1/3}(x).',
    ('2024', '1', '1', '1.1.1'): 'Solve for x: x(x - 3) = 0',
    ('2024', '1', '1', '1.1.2'): 'Solve for x: 2x^2 + 1 = 4x (correct to TWO decimal places)',
    ('2024', '1', '1', '1.1.3'): 'Solve for x: x^2 - 2x - 3 > 0',
    ('2024', '1', '1', '1.1.4'): 'Solve for x: 2^(2x) - 2^(x+2) - 32 = 0',
    ('2024', '1', '1', '1.1.5'): 'Solve for x: sqrt(-2x + 4) - x = 2',
    ('2024', '1', '1', '1.2'):   'Solve for x and y simultaneously: 2x + y = 3 and y^2 + xy = 2',
    ('2024', '1', '1', '1.3'):   'Consider the product (1 + 1/2)(1 + 1/3)(1 + 1/4)... Determine all values of n for which the product is an integer.','''

if old_overrides in src:
    src = src.replace(old_overrides, new_overrides, 1)
    print("✓ Fix 1: Added 2024 Q1 prompts to question_loader")
else:
    print("WARN: PROMPT_OVERRIDES anchor not found. Adding them manually might be needed.")

ql.write_text(src, encoding="utf-8")

# =========================================================
# FIX 2: Force Tutor Focus filter in CLI
# =========================================================
cli = Path("scripts/cli_tutor.py")
cli_backup = cli.with_suffix(f".py.bak_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
cli_backup.write_bytes(cli.read_bytes())
cli_src = cli.read_text(encoding="utf-8")

# The previous patch tried to replace 'if _drill:' but might have failed.
# Let's find exactly where _drill is processed and force the check.

old_focus = '''            try:
                _drill = get_drill_for_skill(learner_id, subq.skill_id)
                if _drill:
                    _lines = format_drill_instruction_for_display(_drill)'''

new_focus = '''            try:
                _drill = get_drill_for_skill(learner_id, subq.skill_id)
                if _drill:
                    # FORCE FILTER: Don't show bracket focus on non-bracket questions
                    if _drill.get("misconception_id") == "M_SIGN_ERROR_READING_ROOT":
                        _prompt_text = getattr(subq, "prompt", "")
                        if "(" not in _prompt_text and ")" not in _prompt_text:
                            _drill = None
                
                if _drill:
                    _lines = format_drill_instruction_for_display(_drill)'''

if old_focus in cli_src:
    cli_src = cli_src.replace(old_focus, new_focus, 1)
    print("✓ Fix 2: Forced Tutor Focus filter (checks 'subq.prompt')")
else:
    print("WARN: Tutor focus anchor not found. Checking alternative location...")
    # Fallback anchor if the first one missed
    old_focus_alt = '''                _drill = get_drill_for_skill(learner_id, subq.skill_id)
                if _drill:'''
    new_focus_alt = '''                _drill = get_drill_for_skill(learner_id, subq.skill_id)
                if _drill:
                    # FORCE FILTER: Don't show bracket focus on non-bracket questions
                    if _drill.get("misconception_id") == "M_SIGN_ERROR_READING_ROOT":
                        _prompt_text = getattr(subq, "prompt", "")
                        if "(" not in _prompt_text and ")" not in _prompt_text:
                            _drill = None
                if _drill:'''
    if old_focus_alt in cli_src:
        cli_src = cli_src.replace(old_focus_alt, new_focus_alt, 1)
        print("✓ Fix 2 (fallback): Forced Tutor Focus filter applied")
    else:
        print("FATAL: Could not find Tutor focus anchor at all.")

cli.write_text(cli_src, encoding="utf-8")
